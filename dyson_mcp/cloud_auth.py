from __future__ import annotations

from libdyson.cloud.account import (
    API_PATH_EMAIL_REQUEST,
    API_PATH_EMAIL_VERIFY,
    DysonAccount,
)
from libdyson.exceptions import DysonLoginFailure, DysonOTPTooFrequently

from dyson_mcp.auth_store import StoredDevice, save_auth, save_pending_login
from dyson_mcp.mqtt_type import resolve_mqtt_product_type


def request_email_otp(email: str, region: str = "GB") -> None:
    account = DysonAccount()
    account.provision_api()
    response = account.request(
        "POST",
        API_PATH_EMAIL_REQUEST,
        params={"country": region, "culture": "en-US"},
        data={"email": email},
        auth=False,
    )
    if response.status_code == 429:
        raise DysonOTPTooFrequently
    challenge_id = response.json()["challengeId"]
    save_pending_login(email, region, challenge_id)


def verify_email_otp(email: str, region: str, challenge_id: str, otp: str, password: str):
    account = DysonAccount()
    account.provision_api()
    response = account.request(
        "POST",
        API_PATH_EMAIL_VERIFY,
        data={
            "email": email,
            "password": password,
            "challengeId": challenge_id,
            "otpCode": otp,
        },
        auth=False,
    )
    if response.status_code == 400:
        raise DysonLoginFailure
    account._auth_info = response.json()
    device_infos = account.devices()
    stored: list[StoredDevice] = []
    for info in device_infos:
        mqtt_type = resolve_mqtt_product_type(info)
        if not mqtt_type:
            continue
        class_type = info.get_device_type() or mqtt_type
        stored.append(
            StoredDevice(
                serial=info.serial,
                name=info.name,
                product_type=info.product_type,
                device_type=class_type,
                mqtt_product_type=mqtt_type,
                credential=info.credential,
            )
        )
    path = save_auth(email, region, account.auth_info or {}, stored)
    return path, stored