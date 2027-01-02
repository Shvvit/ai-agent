from __future__ import annotations

import pytest

from config.model_config import ModelConfig


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com/v1",
        "https://",
        "https://user:pass@example.com/v1",
        "https://example.com/v1?token=secret",
        "https://example.com/v1#fragment",
        "https://example.com:invalid/v1",
    ],
)
def test_model_config_rejects_unsafe_base_urls(url):
    with pytest.raises(ValueError):
        ModelConfig(base_url=url)


def test_model_config_rejects_non_finite_temperature_and_bool_token_limit():
    with pytest.raises(ValueError):
        ModelConfig(temperature=float("nan"))
    with pytest.raises(ValueError):
        ModelConfig(max_output_tokens=True)


def test_model_config_accepts_valid_https_endpoint():
    config = ModelConfig(model="test-model", base_url="https://api.example.com/v1")
    assert config.base_url == "https://api.example.com/v1"


@pytest.mark.parametrize("url", [
    "https://127.0.0.1/v1",
    "https://10.0.0.8/v1",
    "https://169.254.169.254/v1",
    "https://[::1]/v1",
    "https://localhost/v1",
    "https://localhost.localdomain/v1",
    "https://db.localdomain/v1",
    "https://api.local/v1",
    "https://api.example.com:8443/v1",
    "https://api.example.com../v1",
    "https://bad_label.example.com/v1",
    "https://api.example.123/v1",
])
def test_model_config_rejects_private_or_malformed_provider_hosts(url):
    with pytest.raises(ValueError):
        ModelConfig(base_url=url)


@pytest.mark.parametrize("url", [
    "https://api.example.com/v1",
    "https://api.example.com:443/v1",
])
def test_model_config_accepts_public_https_provider_hosts(url):
    assert ModelConfig(base_url=url).base_url == url
