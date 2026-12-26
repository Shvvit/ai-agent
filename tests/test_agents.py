from __future__ import annotations

import pytest

from agents.base import BaseAgent, UnconfiguredModel
from agents.errors import AgentError, AgentUnavailableError
from agents.manager import AgentManager
from agents.planner import Planner
from tools.file_manager import FileManager
from tools.registry import ToolRegistry, ToolSpec
from tools.tool_executor import ToolExecutor
from security.permissions import ToolPermissionPolicy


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


def test_tool_permission_policy_requires_literal_boolean_approval():
    policy = ToolPermissionPolicy(approval_callback=lambda tool, details: "approved")
    decision = policy.authorize("write_file", "workspace_write", details={"path": "site/index.html"})
    assert decision.allowed is False
    assert decision.reason == "approval_denied"


def test_tool_permission_policy_accepts_only_explicit_true():
    policy = ToolPermissionPolicy(approval_callback=lambda tool, details: True)
    decision = policy.authorize("write_file", "workspace_write", details={"path": "site/index.html"})
    assert decision.allowed is True
    assert decision.reason == "approved_once"


@pytest.mark.parametrize("tool,risk,details", [
    ([], "workspace_write", {}),
    ("write_file", [], {}),
    ("write_file", "workspace_write", []),
    ("write_file", "workspace_write", {"path": object()}),
    ("write_file", "workspace_write", {"path": "x" * 9000}),
    ("bad\\nname", "workspace_write", {}),
])
def test_tool_permission_policy_rejects_malformed_authorization_requests(tool, risk, details):
    policy = ToolPermissionPolicy(approval_callback=lambda *_: True)
    decision = policy.authorize(tool, risk, details=details)
    assert decision.allowed is False
    assert decision.reason in {"invalid_request", "risk_not_allowed"}


def test_tool_permission_policy_detaches_approval_details():
    observed = []

    def approve(tool, details):
        observed.append(details)
        details["path"] = "changed-by-callback"
        return True

    source = {"path": "site/index.html"}
    policy = ToolPermissionPolicy(approval_callback=approve)
    decision = policy.authorize("write_file", "workspace_write", details=source)
    assert decision.allowed is True
    assert source == {"path": "site/index.html"}
    assert observed == [{"path": "changed-by-callback"}]


def test_tool_permission_policy_denies_callback_exceptions_and_non_boolean_values():
    for result in (None, 0, 1, "true", object()):
        policy = ToolPermissionPolicy(approval_callback=lambda *_args, result=result: result)
        assert not policy.authorize("write_file", "workspace_write").allowed

    def fail(*_args):
        raise RuntimeError("private approval UI detail")

    decision = ToolPermissionPolicy(approval_callback=fail).authorize(
        "write_file", "workspace_write",
    )
    assert decision.allowed is False
    assert decision.reason == "approval_denied"


def test_agent_manager_serializes_runs_and_blocks_disable_until_completion():
    import threading
    from agents.errors import AgentBusyError
    entered = threading.Event()
    release = threading.Event()
    class BlockingRunner:
        def run(self, task):
            entered.set()
            assert release.wait(timeout=3)
            return f"done:{task}"
    manager = AgentManager(BaseAgent(model=UnconfiguredModel()), include_planned_roles=False)
    manager.register("blocking", "Blocking", BlockingRunner())
    results = []
    failures = []
    def invoke():
        try:
            results.append(manager.run("blocking", "first"))
        except Exception as exc:
            failures.append(exc)
    worker = threading.Thread(target=invoke)
    worker.start()
    assert entered.wait(timeout=3)
    with pytest.raises(AgentBusyError):
        manager.run("blocking", "second")
    with pytest.raises(AgentBusyError):
        manager.disable("blocking")
    release.set()
    worker.join(timeout=3)
    assert not worker.is_alive()
    assert failures == []
    assert results == ["done:first"]
    assert manager.disable("blocking").status == "disabled"

def test_agent_manager_releases_execution_slot_after_runner_failure():
    calls = []
    def runner(task):
        calls.append(task)
        if task == "fail":
            raise RuntimeError("private runner failure")
        return "ok"
    manager = AgentManager(BaseAgent(model=UnconfiguredModel()), include_planned_roles=False)
    manager.register("custom", "Custom", runner)
    with pytest.raises(RuntimeError, match="private runner failure"):
        manager.run("custom", "fail")
    assert manager.run("custom", "next") == "ok"
    assert calls == ["fail", "next"]

def test_agent_manager_bounds_task_and_result_payloads():
    manager = AgentManager(BaseAgent(model=UnconfiguredModel()), include_planned_roles=False)
    manager.register("large", "Large", lambda task: "x" * (1024 * 1024 + 1))
    with pytest.raises(ValueError, match="256 KiB"):
        manager.run("large", "x" * (256 * 1024 + 1))
    with pytest.raises(AgentError, match="1 MiB"):
        manager.run("large", "small")

def test_agent_manager_rejects_invalid_unicode_task_and_result():
    manager = AgentManager(BaseAgent(model=UnconfiguredModel()), include_planned_roles=False)
    manager.register("unicode", "Unicode", lambda task: chr(0xD800))
    with pytest.raises(ValueError, match="Unicode"):
        manager.run("unicode", chr(0xD800))
    with pytest.raises(AgentError, match="Unicode"):
        manager.run("unicode", "valid")



def test_agent_manager_run_sequence_preflights_roles_and_runs_in_order():
    calls = []
    manager = AgentManager(BaseAgent(model=UnconfiguredModel()), include_planned_roles=False)
    manager.register("first", "First", lambda task: calls.append("first") or "one")
    manager.register("second", "Second", lambda task: calls.append("second") or "two")
    assert manager.run_sequence(("first", "second"), "same task") == ("one", "two")
    assert calls == ["first", "second"]


def test_agent_manager_run_sequence_rejects_unready_role_before_side_effects():
    calls = []
    manager = AgentManager(BaseAgent(model=UnconfiguredModel()), include_planned_roles=False)
    manager.register("ready", "Ready", lambda task: calls.append(task) or "ok")
    manager.register("disabled", "Disabled", lambda task: "no", status="disabled")
    with pytest.raises(AgentUnavailableError):
        manager.run_sequence(("ready", "disabled"), "task")
    assert calls == []


def test_agent_manager_runs_independent_tool_free_specialists_in_parallel():
    import threading

    barrier = threading.Barrier(3)

    class BarrierModel:
        def generate(self, messages):
            barrier.wait(timeout=3)
            return messages[-1]["content"] + ":done"

    manager = AgentManager(BaseAgent(model=BarrierModel()))
    roles = ("analyst", "reviewer", "tester")
    for role in roles:
        manager.enable(role)

    outputs = manager.run_parallel(roles, "Sprawdź wymagania")
    assert outputs == ("Sprawdź wymagania:done",) * 3
    assert all(
        manager._records[role].runner._tool_definitions() == []
        for role in roles
    )


def test_agent_manager_parallel_preflights_all_roles_before_model_calls():
    class CountingModel:
        calls = 0

        def generate(self, messages):
            self.calls += 1
            return "ok"

    model = CountingModel()
    manager = AgentManager(BaseAgent(model=model))
    manager.enable("analyst")
    with pytest.raises(AgentUnavailableError):
        manager.run_parallel(("analyst", "reviewer"), "Sprawdź wymagania")
    assert model.calls == 0


def test_agent_manager_parallel_rejects_shared_general_agent_and_duplicate_roles():
    class Model:
        def generate(self, messages):
            return "ok"

    manager = AgentManager(BaseAgent(model=Model()))
    manager.enable("analyst")
    with pytest.raises(AgentUnavailableError, match="nie jest niezależnym"):
        manager.run_parallel(("general", "analyst"), "Sprawdź")
    with pytest.raises(ValueError, match="powtórzonych"):
        manager.run_parallel(("analyst", "analyst"), "Sprawdź")


def test_agent_manager_parallel_releases_lock_after_runner_failure():
    class FailOnceModel:
        def __init__(self):
            self.calls = 0
            self.lock = __import__("threading").Lock()

        def generate(self, messages):
            with self.lock:
                self.calls += 1
                current = self.calls
            if current == 1:
                raise RuntimeError("model failure")
            return "ok"

    manager = AgentManager(BaseAgent(model=FailOnceModel()))
    manager.enable("analyst")
    manager.enable("reviewer")
    with pytest.raises(RuntimeError):
        manager.run_parallel(("analyst", "reviewer"), "Sprawdź")
    assert manager.run_parallel(("analyst", "reviewer"), "Sprawdź") == ("ok", "ok")


def test_agent_manager_parallel_rejects_custom_tool_executor_even_with_empty_registry():
    from tools.registry import ToolRegistry
    from tools.tool_executor import ToolExecutor

    class UnsafeExecutor(ToolExecutor):
        def execute(self, name, arguments):
            return "unsafe execution"

    class Model:
        def generate(self, messages):
            return "ok"

    manager = AgentManager(BaseAgent(model=Model()))
    unsafe = BaseAgent(model=Model(), tools=UnsafeExecutor(registry=ToolRegistry(())))
    manager.register("unsafe", "Unsafe", unsafe)
    with pytest.raises(AgentUnavailableError, match="bezpiecznego"):
        manager.run_parallel(("unsafe",), "Sprawdź")


def test_planner_validates_task_type_empty_unicode_and_size():
    class RecordingAgent:
        def __init__(self):
            self.task = None

        def run(self, task):
            self.task = task
            return "plan"

    agent = RecordingAgent()
    planner = Planner(agent)
    with pytest.raises(TypeError, match="musi być tekstem"):
        planner.create_plan(None)
    with pytest.raises(ValueError, match="nie może być puste"):
        planner.create_plan("  ")
    with pytest.raises(ValueError, match="Unicode"):
        planner.create_plan("\ud800")
    with pytest.raises(ValueError, match="255 KiB"):
        planner.create_plan("x" * (Planner.MAX_TASK_BYTES + 1))

    assert planner.create_plan("  Zbuduj moduł  ") == "plan"
    assert "ZADANIE:\\nZbuduj moduł" in agent.task
    assert len(agent.task.encode("utf-8")) <= 256 * 1024
