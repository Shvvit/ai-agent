from __future__ import annotations

import json
from urllib.request import urlopen

import pytest

from api.local_server import LocalStorefrontServer


def test_desktop_local_server_serves_storefront_and_health_then_stops(tmp_path):
    server = LocalStorefrontServer(port=0, database_path=tmp_path / "orders.db")
    url = server.start()
    try:
        assert server.running
        assert server.url == url
        assert server.start() == url
        with urlopen(url + "api/health", timeout=5) as response:
            assert response.status == 200
            assert json.loads(response.read()) == {"status": "ok"}
        with urlopen(url, timeout=5) as response:
            html = response.read().decode("utf-8")
            assert response.status == 200
            assert "Astra" in html
    finally:
        server.stop()
    assert not server.running
    assert server.url is None
    server.stop()


def test_desktop_local_server_rejects_public_bind_and_invalid_ports(tmp_path):
    for host in ("0.0.0.0", "::", "192.0.2.1"):
        with pytest.raises(ValueError):
            LocalStorefrontServer(host=host, database_path=tmp_path / "orders.db")
    for port in (-1, 65536, True, "8765"):
        with pytest.raises(ValueError):
            LocalStorefrontServer(port=port, database_path=tmp_path / "orders.db")


def test_desktop_local_server_rejects_an_already_bound_port(tmp_path):
    first = LocalStorefrontServer(port=0, database_path=tmp_path / "one.db")
    url = first.start()
    try:
        from urllib.parse import urlsplit
        port = urlsplit(url).port
        second = LocalStorefrontServer(port=port, database_path=tmp_path / "two.db")
        with pytest.raises(OSError):
            second.start()
    finally:
        first.stop()


def test_desktop_local_server_supports_ipv6_loopback_when_available(tmp_path):
    import socket

    if not socket.has_ipv6:
        pytest.skip("IPv6 is unavailable on this runner.")
    server = LocalStorefrontServer(host="::1", port=0, database_path=tmp_path / "ipv6-orders.db")
    try:
        url = server.start()
    except OSError as exc:
        pytest.skip(f"IPv6 loopback is not configured on this runner: {exc}")
    try:
        assert url.startswith("http://[::1]:")
        with urlopen(url + "api/health", timeout=5) as response:
            assert json.loads(response.read()) == {"status": "ok"}
    finally:
        server.stop()