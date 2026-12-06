from types import SimpleNamespace

import pytest

from dyson_mcp.controller import DysonController
from libdyson.exceptions import DysonConnectTimeout


class FakeFan:
    def __init__(self, fail_times: int = 0) -> None:
        self.fail_times = fail_times
        self.connect_calls = 0
        self.disconnect_calls = 0
        self.connected = False

    def connect(self, host: str) -> None:
        self.connect_calls += 1
        self.host = host
        if self.connect_calls <= self.fail_times:
            raise DysonConnectTimeout("timeout")
        self.connected = True

    def disconnect(self) -> None:
        self.disconnect_calls += 1
        self.connected = False

    @property
    def is_connected(self) -> bool:
        return self.connected


def _entry():
    return SimpleNamespace(
        serial="TEST-SERIAL",
        credential="secret",
        mqtt_product_type="527K",
        product_type="527K",
        name="Living Room",
        host=None,
    )


def test_connect_retries_after_mqtt_timeout(monkeypatch):
    fans: list[FakeFan] = []

    def fake_create(self, entry):
        fan = FakeFan(fail_times=1 if not fans else 0)
        fans.append(fan)
        return fan

    monkeypatch.setattr(DysonController, "_create_libdyson_device", fake_create)
    monkeypatch.setattr(
        "dyson_mcp.controller.resolve_connect_host",
        lambda *args, **kwargs: "192.0.2.95",
    )
    monkeypatch.setattr("dyson_mcp.controller.time.sleep", lambda _s: None)

    ctrl = DysonController()
    device = ctrl._connect(_entry())
    assert device is fans[1]
    assert device.is_connected is True
    assert fans[0].disconnect_calls == 1
    assert len(fans) == 2


def test_connect_is_serialized_and_reused(monkeypatch):
    fans: list[FakeFan] = []

    def fake_create(self, entry):
        fan = FakeFan()
        fans.append(fan)
        return fan

    monkeypatch.setattr(DysonController, "_create_libdyson_device", fake_create)
    monkeypatch.setattr(
        "dyson_mcp.controller.resolve_connect_host",
        lambda *args, **kwargs: "192.0.2.95",
    )

    ctrl = DysonController()
    first = ctrl._connect(_entry())
    second = ctrl._connect(_entry())
    assert first is second
    assert len(fans) == 1


def test_connect_gives_up_after_retries(monkeypatch):
    monkeypatch.setattr(
        DysonController,
        "_create_libdyson_device",
        lambda self, entry: FakeFan(fail_times=99),
    )
    monkeypatch.setattr(
        "dyson_mcp.controller.resolve_connect_host",
        lambda *args, **kwargs: "192.0.2.95",
    )
    monkeypatch.setattr("dyson_mcp.controller.time.sleep", lambda _s: None)
    with pytest.raises(ConnectionError, match="Could not reach the Dyson"):
        DysonController()._connect(_entry())
