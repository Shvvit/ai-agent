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
