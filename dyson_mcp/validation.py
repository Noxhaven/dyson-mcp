from __future__ import annotations

import math
from typing import Literal

FanSpeedInput = int | str
FanSpeed = int | Literal["auto"]

MIN_HEAT_TARGET_C = 5.0
MAX_HEAT_TARGET_C = 37.0
MAX_HEAT_TARGET_KELVIN = 310.0


class ValidationError(ValueError):
    pass


def parse_fan_speed(value: FanSpeedInput) -> FanSpeed:
    if isinstance(value, str):
        if value.strip().lower() == "auto":
            return "auto"
        raise ValidationError("fan speed must be an integer 1–10 or the string 'auto'")
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError("fan speed must be an integer 1–10 or the string 'auto'")
    if value < 1 or value > 10:
        raise ValidationError("fan speed must be between 1 and 10, or use 'auto'")
    return value


def parse_heat_target_celsius(target_c: float) -> float:
    if isinstance(target_c, bool) or not isinstance(target_c, (int, float)):
        raise ValidationError("target_c must be a number (Celsius)")
    value = float(target_c)
    if not math.isfinite(value):
        raise ValidationError("target_c must be a finite number (Celsius)")
    if value < MIN_HEAT_TARGET_C or value > MAX_HEAT_TARGET_C:
        raise ValidationError("target_c must be between 5 and 37 °C")
    return value


def parse_oscillation_angles(
    angle_low: int | None, angle_high: int | None
) -> tuple[int | None, int | None]:
    if angle_low is not None and (
        isinstance(angle_low, bool) or not isinstance(angle_low, int) or angle_low < 5 or angle_low > 355
    ):
        raise ValidationError("angle_low must be an integer between 5 and 355")
    if angle_high is not None and (
        isinstance(angle_high, bool) or not isinstance(angle_high, int) or angle_high < 5 or angle_high > 355
    ):
        raise ValidationError("angle_high must be an integer between 5 and 355")
    if (
        angle_low is not None
        and angle_high is not None
        and angle_low != angle_high
        and angle_low + 30 > angle_high
    ):
        raise ValidationError(
            "angle_high must equal angle_low or be at least 30° greater than angle_low"
        )
    return angle_low, angle_high
