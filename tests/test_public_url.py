from __future__ import annotations

import pytest

from security.public_url import is_public_https_url


@pytest.mark.parametrize("url", [
    "https://astra.example/panel/?payment=success&order_id=123",
    "https://app.astra.example:443/cancel",
    "https://[2606:4700:4700::1111]/return",
])
def test_public_https_url_accepts_public_destinations(url):
    assert is_public_https_url(url, max_length=500)


@pytest.mark.parametrize("url", [
    "http://astra.example/return",
    "https://localhost/return",
    "https://localhost.localdomain/return",
    "https://db.localdomain/return",
    "https://127.0.0.1/return",
    "https://10.0.0.1/return",
    "https://169.254.169.254/return",
    "https://[::1]/return",
    "https://[fc00::1]/return",
    "https://astra.example:8443/return",
    "https://user:pass@astra.example/return",
    "https://astra.example../return",
    "https://bad_label.astra.example/return",
    "https://astra.example.123/return",
    "https://astra.c/return",
    "https://astra.example/return#fragment",
    "https://astra.example/return\\evil",
])
def test_public_https_url_rejects_unsafe_destinations(url):
    assert not is_public_https_url(url, max_length=500)


def test_public_https_url_enforces_length_and_input_type():
    assert not is_public_https_url("https://astra.example/" + "x" * 600, max_length=500)
    assert not is_public_https_url(None, max_length=500)
    assert not is_public_https_url("https://astra.example/return", max_length=True)
    assert not is_public_https_url("https://astra.example/return", max_length=0)
