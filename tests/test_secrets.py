from __future__ import annotations

import pytest

from security.secrets import EnvironmentSecretProvider


def test_secret_provider_reads_environment_without_persisting():
    provider = EnvironmentSecretProvider({"AI_API_KEY": "test-secret"})
    assert provider.get("AI_API_KEY") == "test-secret"
    assert provider.get("MISSING") is None
    assert provider.get_first(("MISSING", "AI_API_KEY")) == "test-secret"


def test_secret_provider_rejects_bad_names_and_values():
    with pytest.raises(ValueError):
        EnvironmentSecretProvider({"api-key": "x"}).get("api-key")
    with pytest.raises(ValueError):
        EnvironmentSecretProvider({"AI_API_KEY": "bad\nsecret"}).get("AI_API_KEY")
    with pytest.raises(ValueError):
        EnvironmentSecretProvider({"AI_API_KEY": "x" * 4097}).get("AI_API_KEY")


def test_secret_provider_redacts_long_secret_values():
    assert EnvironmentSecretProvider.redact("Authorization: abcdefgh", ["abcdefgh"]) == "Authorization: [REDACTED]"
    assert EnvironmentSecretProvider.redact("value abc", ["abc"]) == "value abc"


def test_secret_provider_does_not_accept_a_single_string_as_name_collection():
    with pytest.raises(ValueError):
        EnvironmentSecretProvider({"AI_API_KEY": "x"}).get_first("AI_API_KEY")
