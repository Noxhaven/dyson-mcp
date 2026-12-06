from __future__ import annotations

import asyncio
import os
import re
import threading
import time
from typing import Any

from libdyson import get_device
from libdyson.dyson_device import DysonFanDevice
from libdyson.exceptions import (
    DysonConnectTimeout,
    DysonInvalidCredential,
    DysonNotConnected,
)

from dyson_mcp.auth_store import AuthError, StoredAuth, StoredDevice, load_auth
from dyson_mcp.cloud_auth import request_email_otp, verify_email_otp
from dyson_mcp.lan import resolve_connect_host
from dyson_mcp.mqtt_type import is_hot_cool_mqtt_type
from dyson_mcp.status import map_filter_life, map_status
from dyson_mcp.temperature import celsius_to_kelvin
from dyson_mcp.validation import (
    MAX_HEAT_TARGET_KELVIN,
    ValidationError,
    parse_fan_speed,
    parse_heat_target_celsius,
    parse_oscillation_angles,
)

CONNECT_MESSAGE = (
    "Could not reach the Dyson on your LAN. Set DYSON_HOST (or DYSON_HOST_<NAME>) "
    "to the device IP, ensure the purifier is powered and on the same network, "
    "and allow local MQTT (no cloud fallback)."
)


class DysonController:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._connected: DysonFanDevice | None = None
        self._connected_key: str | None = None

    @staticmethod
    def _sanitize(name: str) -> str:
        return re.sub(r"[^A-Za-z0-9]", "_", name).upper()

    def _resolve_host(self, device: StoredDevice) -> str | None:
        if device.host:
            return device.host
        env_global = os.environ.get("DYSON_HOST")
        if env_global:
            return env_global.strip()
        by_name = os.environ.get(f"DYSON_HOST_{self._sanitize(device.name)}")
        if by_name:
            return by_name.strip()
        by_serial = os.environ.get(f"DYSON_HOST_{device.serial}")
        if by_serial:
            return by_serial.strip()
        return None

    def _pick_device(self, stored: StoredAuth, name: str | None) -> StoredDevice:
        if name:
            matches = [d for d in stored.devices if d.name.lower() == name.lower()]
            if not matches:
                raise ValidationError(
                    f"Unknown device {name!r}. Use list_devices for names."
                )
            return matches[0]
        hot_cool = [d for d in stored.devices if is_hot_cool_mqtt_type(d.mqtt_product_type)]
        pool = hot_cool or stored.devices
        if len(pool) == 1:
            return pool[0]
        if len(pool) > 1:
            names = ", ".join(sorted(d.name for d in pool))
            raise ValidationError(
                f"Multiple devices found ({names}). Pass device name explicitly."
            )
        raise AuthError("No devices in auth file")

    CONNECT_ATTEMPTS = 3

    @staticmethod
    def _safe_disconnect(device: DysonFanDevice | None) -> None:
        if device is None:
            return
        try:
            device.disconnect()
        except Exception:
            pass


    def _create_libdyson_device(self, entry: StoredDevice) -> DysonFanDevice:
        device = get_device(entry.serial, entry.credential, entry.mqtt_product_type)
        if device is None or not isinstance(device, DysonFanDevice):
            raise ValidationError(
                f"libdyson could not create a fan device for {entry.name!r}"
            )
        return device

    def _connect(self, entry: StoredDevice) -> DysonFanDevice:
        key = entry.serial
        if not is_hot_cool_mqtt_type(entry.mqtt_product_type):
            raise ValidationError(
                f"Device {entry.name!r} ({entry.product_type}) is not a supported "
                "Hot+Cool HP-series type for this server"
            )

        with self._lock:
            if self._connected is not None and self._connected_key == key:
                if self._connected.is_connected:
                    return self._connected
                self._safe_disconnect(self._connected)
                self._connected = None

            last_exc: Exception | None = None
            host_override = self._resolve_host(entry)
            for attempt in range(1, self.CONNECT_ATTEMPTS + 1):
                device = self._create_libdyson_device(entry)
                host = resolve_connect_host(
                    entry.serial,
                    env_host=host_override,
                    device=device,
                )
                if not host:
                    raise ConnectionError(CONNECT_MESSAGE)
                try:
                    device.connect(host)
                    self._connected = device
                    self._connected_key = key
                    return device
                except DysonInvalidCredential as exc:
                    self._safe_disconnect(device)
                    raise ConnectionError(
                        "Local MQTT rejected credentials (check auth file matches Dyson account)"
                    ) from exc
                except DysonConnectTimeout as exc:
                    last_exc = exc
                    self._safe_disconnect(device)
                except Exception as exc:
                    last_exc = exc
                    self._safe_disconnect(device)
                if attempt < self.CONNECT_ATTEMPTS:
                    time.sleep(float(attempt))
            raise ConnectionError(CONNECT_MESSAGE) from last_exc

    def _with_device(self, name: str | None, fn) -> Any:
        stored = load_auth()
        entry = self._pick_device(stored, name)
        device = self._connect(entry)
        if not device.is_connected:
            raise DysonNotConnected("MQTT connection lost; retry the command")
        return fn(device, entry.name)

    # ---- public sync API (run in thread pool from MCP) ----

    def list_devices_sync(self) -> list[dict[str, Any]]:
        stored = load_auth()
        out = []
        for d in stored.devices:
            out.append(
                {
                    "name": d.name,
                    "serial": d.serial,
                    "product_type": d.product_type,
                    "device_type": d.device_type,
                    "mqtt_product_type": d.mqtt_product_type,
                    "hot_cool": is_hot_cool_mqtt_type(d.mqtt_product_type),
                    "host_override": self._resolve_host(d),
                }
            )
        return out

    def get_status_sync(self, name: str | None = None) -> dict[str, Any]:
        return self._with_device(name, lambda dev, n: map_status(dev, name=n))

    def get_filter_life_sync(self, name: str | None = None) -> dict[str, Any]:
        return self._with_device(name, lambda dev, n: map_filter_life(dev, name=n))

    def set_power_sync(self, on: bool, name: str | None = None) -> str:
        def _run(dev: DysonFanDevice, n: str) -> str:
            if on:
                dev.turn_on()
            else:
                dev.turn_off()
            return f"{n}: power {'on' if on else 'off'}"

        return self._with_device(name, _run)

    def set_fan_speed_sync(
        self, speed: int | str, name: str | None = None
    ) -> str:
        parsed = parse_fan_speed(speed)

        def _run(dev: DysonFanDevice, n: str) -> str:
            if parsed == "auto":
                dev.enable_auto_mode()
                return f"{n}: fan speed set to auto"
            dev.disable_auto_mode()
            dev.set_speed(int(parsed))
            return f"{n}: fan speed set to {parsed}"

        return self._with_device(name, _run)

    def set_heat_sync(
        self,
        on: bool,
        target_c: float | None = None,
        name: str | None = None,
    ) -> str:
        parsed_target = (
            parse_heat_target_celsius(target_c) if target_c is not None else None
        )

        def _run(dev: DysonFanDevice, n: str) -> str:
            if not hasattr(dev, "enable_heat_mode"):
                raise ValidationError("This device does not support heating")
            if on:
                if parsed_target is not None:
                    k = min(MAX_HEAT_TARGET_KELVIN, celsius_to_kelvin(parsed_target))
                    dev.set_heat_target(k)
                    return f"{n}: heat on, target {parsed_target:g}°C"
                dev.enable_heat_mode()
                return f"{n}: heat mode on"
            dev.disable_heat_mode()
            return f"{n}: heat mode off"

        return self._with_device(name, _run)

    def set_night_mode_sync(self, on: bool, name: str | None = None) -> str:
        def _run(dev: DysonFanDevice, n: str) -> str:
            if on:
                dev.enable_night_mode()
            else:
                dev.disable_night_mode()
            return f"{n}: night mode {'on' if on else 'off'}"

        return self._with_device(name, _run)

    def set_oscillation_sync(
        self,
        on: bool,
        angle_low: int | None = None,
        angle_high: int | None = None,
        name: str | None = None,
    ) -> str:
        import inspect

        angle_low, angle_high = parse_oscillation_angles(angle_low, angle_high)

        def _run(dev: DysonFanDevice, n: str) -> str:
            if on:
                params = inspect.signature(dev.enable_oscillation).parameters
                if len(params) >= 2:
                    dev.enable_oscillation(angle_low, angle_high)
                else:
                    if angle_low is not None or angle_high is not None:
                        raise ValidationError(
                            "This device does not support custom oscillation angles"
                        )
                    dev.enable_oscillation()
                return f"{n}: oscillation on"
            dev.disable_oscillation()
            return f"{n}: oscillation off"

        return self._with_device(name, _run)

    def login_request_sync(self, email: str, region: str = "GB") -> None:
        request_email_otp(email, region)

    def login_verify_sync(self, password: str, otp: str) -> str:
        from dyson_mcp.auth_store import clear_pending_login, load_pending_login

        email, region, challenge_id = load_pending_login()
        path, devices = verify_email_otp(email, region, challenge_id, otp, password)
        clear_pending_login()
        hp = [d for d in devices if is_hot_cool_mqtt_type(d.mqtt_product_type)]
        return (
            f"Saved {len(devices)} device(s) ({len(hp)} Hot+Cool) to {path}"
        )


async def run_sync(fn, *args, **kwargs):
    return await asyncio.to_thread(fn, *args, **kwargs)