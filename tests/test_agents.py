from __future__ import annotations

import pytest

from agents.base import BaseAgent, UnconfiguredModel
from agents.errors import AgentError, AgentUnavailableError
from agents.manager import AgentManager


class FakeRunner:
    def run(self, task: str) -> str:
        return f"done:{task}"


def test_default_agent_registry_marks_unconfigured_roles_disabled_and_specialists_planned():
    manager = AgentManager(BaseAgent(model=UnconfiguredModel()))
    records = {item.key: item for item in manager.list_agents()}
    assert records["general"].status == "disabled"
    assert records["planner"].status == "disabled"
    assert records["analyst"].status == "planned"
    assert len(records) == 9
    with pytest.raises(AgentUnavailableError):
        manager.run("general", "task")
    with pytest.raises(AgentUnavailableError):
        manager.run("analyst", "task")


def test_registered_agent_runs_and_can_be_disabled_and_enabled():
    manager = AgentManager(BaseAgent(model=UnconfiguredModel()), include_planned_roles=False)
    manager.register("custom", "Custom", FakeRunner(), description="Test runner", capabilities=("test",))
    assert manager.run("custom", "hello") == "done:hello"
    assert manager.disable("custom").status == "disabled"
    with pytest.raises(AgentUnavailableError):
        manager.run("custom", "hello")
    assert manager.enable("custom").status == "ready"
    assert manager.run("custom", "again") == "done:again"


def test_unconfigured_base_agent_cannot_be_enabled():
    manager = AgentManager(BaseAgent(model=UnconfiguredModel()), include_planned_roles=False)
    with pytest.raises(AgentUnavailableError, match="AI Gateway"):
        manager.enable("general")
    with pytest.raises(AgentUnavailableError, match="AI Gateway"):
        manager.enable("planner")


def test_duplicate_or_invalid_agent_registration_is_rejected():
    manager = AgentManager(BaseAgent(model=UnconfiguredModel()), include_planned_roles=False)
    with pytest.raises(ValueError, match="zarejestrowany"):
        manager.register("general", "duplicate", FakeRunner())
    with pytest.raises(ValueError, match="Klucz agenta"):
        manager.register("Bad Name", "bad", FakeRunner())
    with pytest.raises(ValueError, match="runnera"):
        manager.register("planned", "Planned", FakeRunner(), status="planned")
    with pytest.raises(ValueError, match="musi mieć runnera"):
        manager.register("empty", "Empty", None, status="disabled")


def test_unknown_agent_and_invalid_task_fail_clearly():
    manager = AgentManager(BaseAgent(model=UnconfiguredModel()), include_planned_roles=False)
    with pytest.raises(KeyError, match="Nieznany agent"):
        manager.run("missing", "task")
    with pytest.raises(ValueError, match="nie może być puste"):
        manager.run("general", " ")


def test_agent_runner_must_return_text():
    manager = AgentManager(BaseAgent(model=UnconfiguredModel()), include_planned_roles=False)
    manager.register("bad-result", "Bad", lambda task: 42)
    with pytest.raises(AgentError, match="inny niż tekst"):
        manager.run("bad-result", "task")


def test_agent_manager_rejects_non_string_lookup_keys():
    manager = AgentManager(BaseAgent(model=UnconfiguredModel()), include_planned_roles=False)
    with pytest.raises(TypeError):
        manager.run([], "task")
    with pytest.raises(TypeError):
        manager.disable([])
