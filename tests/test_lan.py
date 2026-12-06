import socket
from types import SimpleNamespace

import pytest
from zeroconf import ServiceListener

from dyson_mcp import lan
from dyson_mcp.lan import (
    discover_host_for_serial,
    discover_via_libdyson,
    resolve_connect_host,
    resolve_hostname,
)


def test_resolve_hostname_passthrough_ipv4():
    assert resolve_hostname("192.0.2.10") == "192.0.2.10"


def test_resolve_hostname_local(monkeypatch):
    def fake_gethostbyname(name):
        assert name == "SERIAL123.local"
        return "192.0.2.55"

    monkeypatch.setattr(socket, "gethostbyname", fake_gethostbyname)
    assert resolve_hostname("SERIAL123.local") == "192.0.2.55"


def test_discover_host_for_serial_uses_service_listener_and_closes_zeroconf_on_error(monkeypatch):
    closed = False
    listeners: list[object] = []

    class FakeZeroconf:
        def close(self) -> None:
            nonlocal closed
            closed = True

    class BoomBrowser:
        def __init__(self, zc, types, listener) -> None:
            listeners.append(listener)
            raise RuntimeError("mdns failure")

    monkeypatch.setattr("zeroconf.Zeroconf", FakeZeroconf)
    monkeypatch.setattr("zeroconf.ServiceBrowser", BoomBrowser)
    monkeypatch.setattr(lan, "Zeroconf", FakeZeroconf, raising=False)
    monkeypatch.setattr(lan, "ServiceBrowser", BoomBrowser, raising=False)

    with pytest.raises(RuntimeError, match="mdns failure"):
        discover_host_for_serial("SERIAL123", timeout=0.01)

    assert closed is True
    assert len(listeners) == 1
    assert isinstance(listeners[0], ServiceListener)


def test_discover_via_libdyson_stops_discovery_on_error(monkeypatch):
    stopped = False

    class FakeDiscovery:
        def register_device(self, device, cb) -> None:
            pass

        def start_discovery(self) -> None:
            pass

        def stop_discovery(self) -> None:
            nonlocal stopped
            stopped = True

    class BoomEvent:
        def set(self) -> None:
            pass

        def wait(self, timeout=None) -> bool:
            raise RuntimeError("wait interrupted")

    monkeypatch.setattr(lan, "DysonDiscovery", FakeDiscovery)
    monkeypatch.setattr(lan.threading, "Event", BoomEvent)

    with pytest.raises(RuntimeError, match="wait interrupted"):
        discover_via_libdyson(SimpleNamespace(serial="SERIAL123"), timeout=0.01)

    assert stopped is True


def test_resolve_connect_host_does_not_repeat_serial_local_lookup(monkeypatch):
    lookups: list[str] = []

    class FakeZeroconf:
        def close(self) -> None:
            pass

    class FakeBrowser:
        def __init__(self, zc, types, listener) -> None:
            pass

        def cancel(self) -> None:
            pass

    class InstantEvent:
        def set(self) -> None:
            pass

        def wait(self, timeout=None) -> bool:
            return False

    def fake_resolve_local(serial: str):
        lookups.append(serial)
        return None

    monkeypatch.setattr("zeroconf.Zeroconf", FakeZeroconf)
    monkeypatch.setattr("zeroconf.ServiceBrowser", FakeBrowser)
    monkeypatch.setattr(lan, "Zeroconf", FakeZeroconf, raising=False)
    monkeypatch.setattr(lan, "ServiceBrowser", FakeBrowser, raising=False)
    monkeypatch.setattr(lan.threading, "Event", InstantEvent)
    monkeypatch.setattr(lan, "resolve_serial_local", fake_resolve_local)

    assert resolve_connect_host("SERIAL123", env_host=None, device=None) is None
    assert lookups == ["SERIAL123"]
