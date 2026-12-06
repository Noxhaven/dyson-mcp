import socket

import pytest

from dyson_mcp.lan import resolve_hostname


def test_resolve_hostname_passthrough_ipv4():
    assert resolve_hostname("192.0.2.10") == "192.0.2.10"


def test_resolve_hostname_local(monkeypatch):
    def fake_gethostbyname(name):
        assert name == "SERIAL123.local"
        return "192.0.2.55"

    monkeypatch.setattr(socket, "gethostbyname", fake_gethostbyname)
    assert resolve_hostname("SERIAL123.local") == "192.0.2.55"