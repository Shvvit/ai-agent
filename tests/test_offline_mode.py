from __future__ import annotations

import pytest

from agents.base import ModelNotConfiguredError, UnconfiguredModel
from config.model_config import ModelConfig


def test_default_model_configuration_is_remote_and_unconfigured(monkeypatch):
    monkeypatch.delenv("AI_PROVIDER", raising=False)
    monkeypatch.delenv("AI_MODEL", raising=False)
    config = ModelConfig.from_env()

    assert config.provider == "openrouter"
    assert config.model == ""
    assert config.base_url.startswith("https://")


def test_unconfigured_model_fails_without_network_access():
    model = UnconfiguredModel()

    with pytest.raises(ModelNotConfiguredError, match="nie jest jeszcze skonfigurowany"):
        model.generate([{"role": "user", "content": "test"}])


def test_model_config_rejects_non_https_endpoint(monkeypatch):
    monkeypatch.setenv("AI_BASE_URL", "http://127.0.0.1:11434")

    with pytest.raises(ValueError, match="HTTPS"):
        ModelConfig.from_env()


def test_model_config_rejects_invalid_temperature(monkeypatch):
    monkeypatch.setenv("AI_TEMPERATURE", "3")

    with pytest.raises(ValueError, match="0–2"):
        ModelConfig.from_env()


def test_model_config_rejects_invalid_output_token_limit(monkeypatch):
    monkeypatch.setenv("AI_MAX_OUTPUT_TOKENS", "0")

    with pytest.raises(ValueError, match="1–32768"):
        ModelConfig.from_env()



def test_engine_persists_failed_task_when_no_model_is_configured(tmp_path):
    from core.engine import AgentEngine
    from storage.task_store import TaskStore

    store = TaskStore(tmp_path / "astra.db")
    engine = AgentEngine(task_store=store)

    with pytest.raises(ModelNotConfiguredError):
        engine.run("Zaplanuj prostą stronę internetową")

    tasks = store.list_tasks(limit=10)
    assert len(tasks) == 1
    assert tasks[0].status == "failed"
    assert "ModelNotConfiguredError" in (tasks[0].error or "")
