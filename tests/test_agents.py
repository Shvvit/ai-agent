from __future__ import annotations

import pytest

from agents.base import BaseAgent, UnconfiguredModel
from agents.errors import AgentError, AgentUnavailableError
from agents.manager import AgentManager
from tools.file_manager import FileManager
from tools.registry import ToolRegistry, ToolSpec
from tools.tool_executor import ToolExecutor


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


def test_agent_exposes_the_same_registry_as_its_executor(tmp_path):
    registry = ToolRegistry((ToolSpec(
        "read_file", "Read", {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
            "additionalProperties": False,
        }
    ),))
    executor = ToolExecutor(
        file_manager=FileManager(tmp_path / "workspace"),
        registry=registry,
    )
    agent = BaseAgent(model=UnconfiguredModel(), tools=executor)
    assert [item["function"]["name"] for item in agent._tool_definitions()] == ["read_file"]


def test_agent_does_not_send_sensitive_exception_text_back_to_model(tmp_path):
    class ToolFailingModel:
        def __init__(self):
            self.calls = 0
            self.seen = []

        def generate_with_tools(self, messages, definitions):
            self.calls += 1
            if self.calls == 1:
                return {"tool_calls": [{
                    "id": "call-1",
                    "function": {"name": "read_file", "arguments": {"path": "missing.txt"}},
                }]}
            self.seen = list(messages)
            return {"content": "Zakończono."}

    class FailingExecutor(ToolExecutor):
        def execute(self, name, arguments):
            raise FileNotFoundError("/private/user/home/secret.txt")

    model = ToolFailingModel()
    executor = FailingExecutor(file_manager=FileManager(tmp_path / "workspace"))
    agent = BaseAgent(model=model, tools=executor)
    assert agent.run("Odczytaj plik") == "Zakończono."
    tool_message = next(item for item in model.seen if item["role"] == "tool")
    assert "/private/user/home/secret.txt" not in tool_message["content"]
    assert "FileNotFoundError" in tool_message["content"]



def test_base_agent_audits_malformed_json_tool_arguments(tmp_path):
    class AuditRecorder:
        def __init__(self):
            self.events = []

        def append(self, action, *, details=None):
            self.events.append((action, details))

    class MalformedToolModel:
        def __init__(self):
            self.calls = 0

        def generate_with_tools(self, messages, definitions):
            self.calls += 1
            if self.calls == 1:
                return {"tool_calls": [{
                    "id": "bad-json",
                    "function": {"name": "read_file", "arguments": "{not-json; private-value}"},
                }]}
            return {"content": "Odrzucono nieprawidłowe wywołanie."}

    audit = AuditRecorder()
    executor = ToolExecutor(
        file_manager=FileManager(tmp_path / "workspace"),
        audit_log=audit,
    )
    agent = BaseAgent(model=MalformedToolModel(), tools=executor)

    assert agent.run("Test malformed tool call") == "Odrzucono nieprawidłowe wywołanie."
    assert audit.events == [(
        "tool.execution.denied",
        {"tool": "read_file", "risk": "unknown", "reason": "InvalidJSON"},
    )]
    assert "private-value" not in repr(audit.events)
