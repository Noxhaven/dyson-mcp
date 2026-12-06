from __future__ import annotations

import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DEFAULT_AUTH_FILE = Path.home() / ".config" / "dyson-mcp" / "auth.json"
DEFAULT_PENDING_FILE = Path.home() / ".config" / "dyson-mcp" / "pending_login.json"


class AuthError(Exception):
    pass


def auth_file_path() -> Path:
    raw = os.environ.get("DYSON_AUTH_FILE")
    return Path(raw) if raw else DEFAULT_AUTH_FILE


def pending_login_path() -> Path:
    auth = auth_file_path()
    if os.environ.get("DYSON_AUTH_FILE"):
        return auth.parent / "pending_login.json"
    return DEFAULT_PENDING_FILE


@dataclass
class StoredDevice:
    serial: str
    name: str
    product_type: str
    device_type: str
    mqtt_product_type: str
    credential: str
    host: str | None = None


@dataclass
class StoredAuth:
    email: str
    region: str
    auth_info: dict[str, Any]
    devices: list[StoredDevice]


def _secure_write(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    path.chmod(stat.S_IRUSR | stat.S_IWUSR)
    return path


def save_auth(
    email: str,
    region: str,
    auth_info: dict[str, Any],
    devices: list[StoredDevice],
    path: Path | None = None,
) -> Path:
    target = path or auth_file_path()
    payload = {
        "email": email,
        "region": region,
        "auth_info": auth_info,
        "devices": [
            {
                "serial": d.serial,
                "name": d.name,
                "product_type": d.product_type,
                "device_type": d.device_type,
                "mqtt_product_type": d.mqtt_product_type,
                "credential": d.credential,
                **({"host": d.host} if d.host else {}),
            }
            for d in devices
        ],
    }
    return _secure_write(target, payload)


def load_auth(path: Path | None = None) -> StoredAuth:
    target = path or auth_file_path()
    if not target.is_file():
        raise AuthError(
            f"No Dyson login saved at {target}. "
            "Run: dyson-mcp login request YOU@example.com"
        )
    try:
        payload: dict[str, Any] = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise AuthError(f"Auth file is not valid JSON: {target}") from exc
    email = payload.get("email")
    region = payload.get("region", "GB")
    auth_info = payload.get("auth_info")
    if not email or not isinstance(auth_info, dict):
        raise AuthError(f"Auth file is missing email or auth_info: {target}")
    devices_raw = payload.get("devices")
    if not isinstance(devices_raw, list) or not devices_raw:
        raise AuthError(f"Auth file has no devices: {target}")
    devices: list[StoredDevice] = []
    for raw in devices_raw:
        if not isinstance(raw, dict):
            continue
        serial = raw.get("serial")
        credential = raw.get("credential")
        device_type = raw.get("device_type")
        mqtt_product_type = raw.get("mqtt_product_type") or device_type
        if not serial or not credential or not mqtt_product_type:
            continue
        devices.append(
            StoredDevice(
                serial=str(serial),
                name=str(raw.get("name") or serial),
                product_type=str(raw.get("product_type") or ""),
                device_type=str(device_type or mqtt_product_type),
                mqtt_product_type=str(mqtt_product_type),
                credential=str(credential),
                host=raw.get("host"),
            )
        )
    if not devices:
        raise AuthError(f"Auth file has no usable devices: {target}")
    return StoredAuth(
        email=str(email),
        region=str(region),
        auth_info=auth_info,
        devices=devices,
    )


def save_pending_login(email: str, region: str, challenge_id: str) -> Path:
    path = pending_login_path()
    return _secure_write(
        path,
        {"email": email, "region": region, "challenge_id": challenge_id},
    )


def load_pending_login() -> tuple[str, str, str]:
    path = pending_login_path()
    if not path.is_file():
        raise AuthError(
            f"No pending login at {path}. Run: dyson-mcp login request YOU@example.com"
        )
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise AuthError(f"Pending login file is not valid JSON: {path}") from exc
    email = payload.get("email")
    region = payload.get("region")
    challenge_id = payload.get("challenge_id")
    if not email or not region or not challenge_id:
        raise AuthError(f"Pending login is incomplete: {path}")
    return str(email), str(region), str(challenge_id)


def clear_pending_login() -> None:
    path = pending_login_path()
    if path.is_file():
        path.unlink()