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
    with pytest.raises(ValueError):
        LocalStorefrontServer(host="0.0.0.0", database_path=tmp_path / "orders.db")
    for port in (-1, 65536, True, "8765"):
        with pytest.raises(ValueError):
            LocalStorefrontServer(port=port, database_path=tmp_path / "orders.db")


def test_desktop_local_server_reports_port_conflict(tmp_path):
    first = LocalStorefrontServer(port=0, database_path=tmp_path / "one.db")
    url = first.start()
    try:
        from urllib.parse import urlsplit
        from urllib.request import urlopen
        port = urlsplit(url).port
        second = LocalStorefrontServer(port=port, database_path=tmp_path / "two.db")
        with pytest.raises(OSError):
            second.start()
    finally:
        first.stop()
