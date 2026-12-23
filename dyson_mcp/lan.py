from __future__ import annotations

import socket
import threading

from libdyson.discovery import TYPE_DYSON_FAN, DysonDiscovery
from libdyson.dyson_device import DysonDevice
from zeroconf import ServiceBrowser, ServiceListener, Zeroconf

DISCOVERY_TIMEOUT = 15


def resolve_hostname(host: str) -> str:
    """Return an IPv4 address string, resolving *.local when needed."""
    host = host.strip()
    if not host:
        raise ValueError("empty host")
    try:
        socket.inet_aton(host)
        return host
    except OSError:
        pass
    return socket.gethostbyname(host)


def resolve_serial_local(serial: str) -> str | None:
    try:
        return resolve_hostname(f"{serial}.local")
    except OSError:
        return None


def discover_host_for_serial(serial: str, timeout: float = DISCOVERY_TIMEOUT) -> str | None:
    """mDNS browse for _dyson_mqtt._tcp; match service name <type>_<serial>."""
    found: dict[str, str] = {}
    event = threading.Event()

    class _Listener(ServiceListener):
        def add_service(self, zc: Zeroconf, type_: str, name: str) -> None:
            if type_ != TYPE_DYSON_FAN:
                return
            info = zc.get_service_info(type_, name, timeout=3000)
            if info is None:
                return
            base = name.split(".")[0]
            parts = base.split("_", 1)
            if len(parts) != 2 or parts[1] != serial:
                return
            if info.addresses:
                found["host"] = socket.inet_ntoa(info.addresses[0])
            else:
                found["host"] = f"{serial}.local"
            event.set()

        def update_service(self, zc: Zeroconf, type_: str, name: str) -> None:
            self.add_service(zc, type_, name)

        def remove_service(self, zc: Zeroconf, type_: str, name: str) -> None:
            return

    zc = Zeroconf()
    browser: ServiceBrowser | None = None
    try:
        browser = ServiceBrowser(zc, [TYPE_DYSON_FAN], _Listener())
        event.wait(timeout=timeout)
    finally:
        if browser is not None:
            try:
                browser.cancel()
            except Exception:
                pass
        zc.close()

    raw = found.get("host")
    if not raw:
        return None
    try:
        return resolve_hostname(raw)
    except OSError:
        return None


def discover_via_libdyson(device: DysonDevice, timeout: float = DISCOVERY_TIMEOUT) -> str | None:
    discovery = DysonDiscovery()
    found: list[str] = []
    event = threading.Event()

    def _cb(host: str) -> None:
        found.append(host)
        event.set()

    discovery.register_device(device, _cb)
    discovery.start_discovery()
    try:
        event.wait(timeout=timeout)
    finally:
        discovery.stop_discovery()
    if found:
        try:
            return resolve_hostname(found[0])
        except OSError:
            return resolve_serial_local(device.serial)
    return None


def resolve_connect_host(
    serial: str,
    *,
    env_host: str | None,
    device: DysonDevice | None = None,
) -> str | None:
    if env_host:
        try:
            return resolve_hostname(env_host)
        except OSError:
            pass
    if device is not None:
        host = discover_via_libdyson(device)
        if host:
            return host
    host = discover_host_for_serial(serial)
    if host:
        return host
    return resolve_serial_local(serial)
