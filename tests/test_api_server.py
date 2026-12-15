from __future__ import annotations

import pytest

from api.server import validate_bind_host


@pytest.mark.parametrize("host", ["127.0.0.1", "::1", "localhost"])
def test_development_server_accepts_loopback_only(host):
    assert validate_bind_host(host) == host


@pytest.mark.parametrize("host", ["0.0.0.0", "::", "192.0.2.10", "example.com", ""])
def test_development_server_rejects_public_or_ambiguous_bind_hosts(host):
    with pytest.raises(ValueError):
        validate_bind_host(host)
