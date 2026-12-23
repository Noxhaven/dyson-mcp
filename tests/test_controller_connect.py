import threading
import time
from types import SimpleNamespace

import pytest
from libdyson.exceptions import DysonConnectTimeout, DysonInvalidCredential

from dyson_mcp.controller import DysonController


class FakeFan:
    def __init__(self, fail_times: int = 0, error: Exception | None = None) -> None:
        self.fail_times = fail_times
        self.error = error
        self.connect_calls = 0
        self.disconnect_calls = 0
        self.connected = False

    def connect(self, host: str) -> None:
        self.connect_calls += 1
        self.host = host
        if self.error is not None:
            raise self.error
        if self.connect_calls <= self.fail_times:
            raise DysonConnectTimeout("timeout")
        self.connected = True

    def disconnect(self) -> None:
        self.disconnect_calls += 1
        self.connected = False

    @property
    def is_connected(self) -> bool:
        return self.connected


def _entry(serial: str = "TEST-SERIAL", name: str = "Living Room"):
    return SimpleNamespace(
        serial=serial,
        credential="secret",
        mqtt_product_type="527K",
        product_type="527K",
        name=name,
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
    active = 0
    max_active = 0
    counter_lock = threading.Lock()
    entered_connect = threading.Event()

    class SlowFan(FakeFan):
        def connect(self, host: str) -> None:
            nonlocal active, max_active
            with counter_lock:
                active += 1
                max_active = max(max_active, active)
            entered_connect.set()
            time.sleep(0.05)
            try:
                super().connect(host)
            finally:
                with counter_lock:
                    active -= 1

    def fake_create(self, entry):
        fan = SlowFan()
        fans.append(fan)
        return fan

    monkeypatch.setattr(DysonController, "_create_libdyson_device", fake_create)
    monkeypatch.setattr(
        "dyson_mcp.controller.resolve_connect_host",
        lambda *args, **kwargs: "192.0.2.95",
    )

    ctrl = DysonController()
    entry = _entry()
    results: list[FakeFan] = []
    errors: list[Exception] = []

    def worker(wait_for_first: bool) -> None:
        try:
            if wait_for_first:
                assert entered_connect.wait(timeout=2.0)
            results.append(ctrl._connect(entry))
        except Exception as exc:
            errors.append(exc)

    t1 = threading.Thread(target=worker, args=(False,))
    t2 = threading.Thread(target=worker, args=(True,))
    t1.start()
    t2.start()
    t1.join(timeout=5.0)
    t2.join(timeout=5.0)

    assert not errors
    assert len(results) == 2
    assert results[0] is results[1]
    assert len(fans) == 1
    assert max_active == 1


def test_connect_disconnects_previous_device_when_switching(monkeypatch):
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
    first = ctrl._connect(_entry(serial="SERIAL-A", name="Living Room"))
    second = ctrl._connect(_entry(serial="SERIAL-B", name="Office"))

    assert first is fans[0]
    assert second is fans[1]
    assert fans[0].disconnect_calls == 1
    assert fans[0].is_connected is False
    assert fans[1].is_connected is True


def test_connect_does_not_retry_on_invalid_credential(monkeypatch):
    fans: list[FakeFan] = []

    def fake_create(self, entry):
        fan = FakeFan(error=DysonInvalidCredential())
        fans.append(fan)
        return fan

    monkeypatch.setattr(DysonController, "_create_libdyson_device", fake_create)
    monkeypatch.setattr(
        "dyson_mcp.controller.resolve_connect_host",
        lambda *args, **kwargs: "192.0.2.95",
    )
    monkeypatch.setattr("dyson_mcp.controller.time.sleep", lambda _s: None)

    with pytest.raises(ConnectionError, match="Local MQTT rejected credentials"):
        DysonController()._connect(_entry())
    assert len(fans) == 1
    assert fans[0].disconnect_calls == 1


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
