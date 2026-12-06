from __future__ import annotations

from typing import Any

from libdyson.const import ENVIRONMENTAL_FAIL, ENVIRONMENTAL_INIT, ENVIRONMENTAL_OFF
from libdyson.dyson_device import DysonFanDevice

from dyson_mcp.temperature import kelvin_to_celsius


def _env_value(raw: int | float | None) -> int | float | None:
    if raw in (ENVIRONMENTAL_OFF, ENVIRONMENTAL_INIT, ENVIRONMENTAL_FAIL, None):
        return None
    return raw


def air_quality_summary(pm25: int | None) -> str | None:
    if pm25 is None:
        return None
    if pm25 <= 12:
        return "good"
    if pm25 <= 35:
        return "moderate"
    if pm25 <= 55:
        return "unhealthy_for_sensitive"
    if pm25 <= 150:
        return "unhealthy"
    return "very_unhealthy"


def map_status(device: DysonFanDevice, *, name: str) -> dict[str, Any]:
    temp_k = device.temperature
    temp_c = None if temp_k is None else kelvin_to_celsius(float(temp_k))
    pm25 = _env_value(device.particulate_matter_2_5)
    pm10 = _env_value(device.particulate_matter_10)
    voc = _env_value(device.volatile_organic_compounds)
    no2 = _env_value(device.nitrogen_dioxide)
    humidity = _env_value(device.humidity)

    speed = device.speed
    fan_speed: int | str | None
    if device.auto_mode:
        fan_speed = "auto"
    elif speed is None:
        fan_speed = None
    else:
        fan_speed = speed

    heat_target_c = None
    if hasattr(device, "heat_target"):
        try:
            ht = device.heat_target
            if ht is not None:
                heat_target_c = round(kelvin_to_celsius(float(ht)), 1)
        except (TypeError, ValueError):
            heat_target_c = None

    osc_angle: dict[str, int] | None = None
    if hasattr(device, "oscillation_angle_low") and hasattr(device, "oscillation_angle_high"):
        try:
            osc_angle = {
                "low": int(device.oscillation_angle_low),
                "high": int(device.oscillation_angle_high),
            }
        except (TypeError, ValueError):
            osc_angle = None

    return {
        "device": name,
        "power": device.is_on,
        "fan_speed": fan_speed,
        "auto_mode": device.auto_mode,
        "heat_mode": getattr(device, "heat_mode_is_on", None),
        "heating": getattr(device, "heat_status_is_on", None),
        "target_temp_c": heat_target_c,
        "night_mode": device.night_mode,
        "oscillation": device.oscillation,
        "oscillation_angles": osc_angle,
        "environment": {
            "temperature_c": round(temp_c, 1) if temp_c is not None else None,
            "humidity_pct": humidity,
            "pm2_5": pm25,
            "pm10": pm10,
            "voc_index": voc,
            "no2_index": no2,
            "air_quality_summary": air_quality_summary(pm25 if isinstance(pm25, int) else None),
        },
        "filters": {
            "hepa_life_pct": device.hepa_filter_life,
            "carbon_life_pct": device.carbon_filter_life,
        },
    }


def map_filter_life(device: DysonFanDevice, *, name: str) -> dict[str, Any]:
    return {
        "device": name,
        "hepa_life_pct": device.hepa_filter_life,
        "carbon_life_pct": device.carbon_filter_life,
    }