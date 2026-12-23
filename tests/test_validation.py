from pathlib import Path

import pytest
from libdyson import get_device

from dyson_mcp.controller import DysonController
from dyson_mcp.validation import (
    ValidationError,
    parse_fan_speed,
    parse_heat_target_celsius,
    parse_oscillation_angles,
)

PACKAGE_DIR = Path(__file__).resolve().parents[1] / "dyson_mcp"


def test_fan_speed_auto():
    assert parse_fan_speed("auto") == "auto"
    assert parse_fan_speed("  AUTO ") == "auto"


def test_fan_speed_int():
    assert parse_fan_speed(5) == 5


def test_fan_speed_bounds():
    with pytest.raises(ValidationError):
        parse_fan_speed(0)
    with pytest.raises(ValidationError):
        parse_fan_speed(11)


@pytest.mark.parametrize("bad", [True, False, "5", 5.5])
def test_fan_speed_rejects_bool_and_invalid_types(bad):
    with pytest.raises(ValidationError):
        parse_fan_speed(bad)  # type: ignore[arg-type]


def test_heat_target_c():
    assert parse_heat_target_celsius(5) == 5.0
    assert parse_heat_target_celsius(22) == 22.0
    assert parse_heat_target_celsius(37) == 37.0
    with pytest.raises(ValidationError):
        parse_heat_target_celsius(4)
    with pytest.raises(ValidationError):
        parse_heat_target_celsius(38)


@pytest.mark.parametrize("bad", [True, False, float("nan"), float("inf"), float("-inf")])
def test_heat_target_rejects_bool_and_non_finite(bad):
    with pytest.raises(ValidationError):
        parse_heat_target_celsius(bad)


def test_oscillation_angles_validation():
    assert parse_oscillation_angles(None, None) == (None, None)
    assert parse_oscillation_angles(45, 180) == (45, 180)
    assert parse_oscillation_angles(90, 90) == (90, 90)
    assert parse_oscillation_angles(5, 355) == (5, 355)
    for bad in [(4, 90), (45, 356), (50, 70), (True, 90), (45, True)]:
        with pytest.raises(ValidationError):
            parse_oscillation_angles(*bad)  # type: ignore[arg-type]


@pytest.mark.parametrize("target_c", [5, 22, 36.85, 37])
def test_set_heat_sync_accepts_full_documented_range_with_libdyson(monkeypatch, target_c):
    dev = get_device("TEST-SERIAL", "secret", "527K")
    sent: list[dict] = []
    monkeypatch.setattr(dev, "_set_configuration", lambda **kw: sent.append(kw))

    ctrl = DysonController()
    monkeypatch.setattr(ctrl, "_with_device", lambda name, fn: fn(dev, "Living Room"))
    msg = ctrl.set_heat_sync(True, target_c=target_c)
    assert "heat on" in msg
    assert len(sent) == 1
    assert sent[0]["hmod"] == "HEAT"
    assert 2740 <= int(sent[0]["hmax"]) <= 3100


def test_set_heat_sync_validates_target_before_connecting(monkeypatch):
    def fail_if_called(*args, **kwargs):
        raise AssertionError("set_heat_sync must validate target_c before connecting")

    ctrl = DysonController()
    monkeypatch.setattr(ctrl, "_with_device", fail_if_called)
    with pytest.raises(ValidationError):
        ctrl.set_heat_sync(True, target_c=99)


def test_set_oscillation_sync_supports_hot_cool_link_zero_arg(monkeypatch):
    dev = get_device("TEST-SERIAL", "secret", "455")
    sent: list[dict] = []
    monkeypatch.setattr(dev, "_set_configuration", lambda **kw: sent.append(kw))

    ctrl = DysonController()
    monkeypatch.setattr(ctrl, "_with_device", lambda name, fn: fn(dev, "Living Room"))
    assert ctrl.set_oscillation_sync(True) == "Living Room: oscillation on"
    assert sent == [{"oson": "ON"}]
    with pytest.raises(ValidationError, match="custom oscillation angles"):
        ctrl.set_oscillation_sync(True, angle_low=45, angle_high=180)


def test_no_type_ignore_suppressions_in_package():
    offenders: list[str] = []
    for py_file in sorted(PACKAGE_DIR.rglob("*.py")):
        for lineno, line in enumerate(py_file.read_text(encoding="utf-8").splitlines(), start=1):
            if "# type: ignore" in line:
                offenders.append(f"{py_file.name}:{lineno}: {line.strip()}")
    assert not offenders, (
        "Fix type annotations instead of suppressing with `# type: ignore`:\n"
        + "\n".join(offenders)
    )
