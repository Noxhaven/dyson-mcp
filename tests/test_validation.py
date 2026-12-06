import pytest

from dyson_mcp.validation import ValidationError, parse_fan_speed, parse_heat_target_celsius


def test_fan_speed_auto():
    assert parse_fan_speed("auto") == "auto"


def test_fan_speed_int():
    assert parse_fan_speed(5) == 5


def test_fan_speed_bounds():
    with pytest.raises(ValidationError):
        parse_fan_speed(0)
    with pytest.raises(ValidationError):
        parse_fan_speed(11)


def test_heat_target_c():
    assert parse_heat_target_celsius(22) == 22.0
    with pytest.raises(ValidationError):
        parse_heat_target_celsius(4)
    with pytest.raises(ValidationError):
        parse_heat_target_celsius(38)