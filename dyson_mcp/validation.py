from __future__ import annotations

from typing import Literal

FanSpeedInput = int | Literal["auto"]


class ValidationError(ValueError):
    pass


def parse_fan_speed(value: FanSpeedInput) -> int | Literal["auto"]:
    if isinstance(value, str):
        key = value.strip().lower()
        if key == "auto":
            return "auto"
        raise ValidationError("fan speed must be an integer 1–10 or the string 'auto'")
    if not isinstance(value, int):
        raise ValidationError("fan speed must be an integer 1–10 or the string 'auto'")
    if value < 1 or value > 10:
        raise ValidationError("fan speed must be between 1 and 10, or use 'auto'")
    return value


def parse_heat_target_celsius(target_c: float) -> float:
    if not isinstance(target_c, (int, float)):
        raise ValidationError("target_c must be a number (Celsius)")
    if target_c < 5 or target_c > 37:
        raise ValidationError("target_c must be between 5 and 37 °C")
    return float(target_c)


def parse_oscillation_angles(
    angle_low: int | None, angle_high: int | None
) -> tuple[int | None, int | None]:
    if angle_low is not None:
        if not isinstance(angle_low, int) or angle_low < 5 or angle_low > 355:
            raise ValidationError("angle_low must be an integer between 5 and 355")
    if angle_high is not None:
        if not isinstance(angle_high, int) or angle_high < 5 or angle_high > 355:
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