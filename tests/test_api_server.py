from __future__ import annotations

import socket

import pytest
from wsgiref.simple_server import WSGIServer

from api.server import validate_bind_host


@pytest.mark.parametrize("host", ["127.0.0.1", "::1", "localhost"])
def test_development_server_accepts_loopback_only(host):
    assert validate_bind_host(host) == host


@pytest.mark.parametrize("host", ["0.0.0.0", "::", "192.0.2.10", "example.com", ""])
def test_development_server_rejects_public_or_ambiguous_bind_hosts(host):
    with pytest.raises(ValueError):
        validate_bind_host(host)



def test_server_factory_selects_ipv6_socket_for_ipv6_loopback(monkeypatch):
    captured = {}
    def fake_make_server(host, port, app, *, server_class):
        captured["host"] = host
        captured["server_class"] = server_class
        return object()
    monkeypatch.setattr("api.server.make_server", fake_make_server)
    result = __import__("api.server", fromlist=["create_server"]).create_server("::1", 8765, object())
    assert result is not None
    assert captured["host"] == "::1"
    assert issubclass(captured["server_class"], WSGIServer)
    assert captured["server_class"].address_family == socket.AF_INET6
