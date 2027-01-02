from __future__ import annotations

import threading

import pytest

from agents.base import BaseAgent
from agents.manager import AgentManager
from agents.orchestrator import AgentOrchestrationError, AgentOrchestrator


def test_parallel_orchestrator_runs_independent_specialists_and_preserves_order():
    barrier = threading.Barrier(2)

    class BarrierModel:
        def generate(self, messages):
            barrier.wait(timeout=3)
            return messages[-1]["content"] + " — gotowe"

    manager = AgentManager(BaseAgent(model=BarrierModel()))
    roles = ("analyst", "reviewer")
    for role in roles:
        manager.enable(role)

    result = AgentOrchestrator(manager).run_parallel("Zbadaj problem", roles)
    assert [step.agent_key for step in result.steps] == list(roles)
    assert [step.output for step in result.steps] == ["Zbadaj problem — gotowe"] * 2
    assert "## Analityk" in result.output
    assert "## Recenzent" in result.output


def test_parallel_orchestrator_sanitizes_agent_failures():
    class BrokenModel:
        def generate(self, messages):
            raise RuntimeError("sensitive provider response")

    manager = AgentManager(BaseAgent(model=BrokenModel()))
    manager.enable("analyst")
    with pytest.raises(AgentOrchestrationError) as error:
        AgentOrchestrator(manager).run_parallel("Zbadaj problem", ("analyst",))
    assert error.value.code == "agent_parallel_failed"
    assert "sensitive provider response" not in str(error.value)


def test_sequential_orchestrator_remains_available():
    class Model:
        def generate(self, messages):
            return messages[-1]["content"] + " — wynik"

    manager = AgentManager(BaseAgent(model=Model()))
    for role in ("analyst", "reviewer"):
        manager.enable(role)
    result = AgentOrchestrator(manager).run("Zbadaj problem", ("analyst", "reviewer"))
    assert len(result.steps) == 2
    assert all(step.output == "Zbadaj problem — wynik" for step in result.steps)


def test_parallel_specialist_cannot_execute_workspace_tool_calls(tmp_path):
    from tools.file_manager import FileManager
    from tools.tool_executor import ToolExecutor

    class ToolCallingModel:
        calls = 0

        def generate_with_tools(self, messages, tools):
            self.calls += 1
            assert tools == []
            if self.calls == 1:
                return {
                    "content": "",
                    "tool_calls": [{
                        "id": "blocked-write",
                        "function": {
                            "name": "write_file",
                            "arguments": {"path": "pwned.txt", "content": "not allowed"},
                        },
                    }],
                }
            return {"content": "Analiza zakończona bez dostępu do plików.", "tool_calls": []}

        def generate(self, messages):
            raise AssertionError("Specjalista powinien użyć ścieżki tool-aware")

    workspace = tmp_path / "workspace"
    base = BaseAgent(
        model=ToolCallingModel(),
        tools=ToolExecutor(file_manager=FileManager(workspace)),
    )
    manager = AgentManager(base)
    manager.enable("analyst")

    result = AgentOrchestrator(manager).run_parallel("Sprawdź ten projekt", ("analyst",))
    assert "bez dostępu do plików" in result.output
    assert not (workspace / "pwned.txt").exists()



def test_orchestrator_persists_run_and_resumes_after_model_failure(tmp_path):
    from agents.run_store import AgentRunStore

    class FlakyModel:
        calls = 0
        def generate(self, messages):
            self.calls += 1
            if self.calls == 1:
                raise RuntimeError("sensitive provider response")
            return "Wynik po wznowieniu"

    manager = AgentManager(BaseAgent(model=FlakyModel()))
    manager.enable("analyst")
    store = AgentRunStore(tmp_path / "astra.db")
    orchestrator = AgentOrchestrator(manager, store)
    with pytest.raises(AgentOrchestrationError):
        orchestrator.run_parallel("Zbadaj problem", ("analyst",))
    run_id = store.list_runs()[0]["id"]
    assert store.get_run(run_id)["status"] == "failed"
    result = orchestrator.resume(run_id)
    assert result.run_id == run_id
    assert result.steps[0].output == "Wynik po wznowieniu"
    assert store.get_run(run_id)["status"] == "succeeded"


def test_orchestrator_resume_rejects_roles_with_workspace_capabilities(tmp_path):
    from agents.run_store import AgentRunStore

    class Model:
        def generate(self, messages):
            return "Wynik"

    manager = AgentManager(BaseAgent(model=Model()))
    store = AgentRunStore(tmp_path / "astra.db")
    run_id = store.start_run("task", ("general",), "sequential", ("Agent ogólny",))
    store.fail_run(run_id, "simulated_interruption", lease_token=store.get_lease_token(run_id))
    orchestrator = AgentOrchestrator(manager, store)
    with pytest.raises(AgentOrchestrationError) as error:
        orchestrator.resume(run_id)
    assert error.value.code == "resume_not_safe"
    assert store.get_run(run_id)["status"] == "failed"


def test_orchestrator_returns_persistent_run_id(tmp_path):
    from agents.run_store import AgentRunStore

    class Model:
        def generate(self, messages):
            return "Gotowe"

    manager = AgentManager(BaseAgent(model=Model()))
    manager.enable("analyst")
    store = AgentRunStore(tmp_path / "astra.db")
    result = AgentOrchestrator(manager, store).run("Zadanie", ("analyst",))
    assert result.run_id
    assert store.get_run(result.run_id)["status"] == "succeeded"


def test_sequential_resume_skips_already_checkpointed_roles(tmp_path):
    from agents.run_store import AgentRunStore

    class FailOnSecondCall:
        calls = 0
        def generate(self, messages):
            self.calls += 1
            if self.calls == 2:
                raise RuntimeError("temporary model failure")
            return f"result-{self.calls}"

    model = FailOnSecondCall()
    manager = AgentManager(BaseAgent(model=model))
    for role in ("analyst", "reviewer"):
        manager.enable(role)
    store = AgentRunStore(tmp_path / "astra.db")
    orchestrator = AgentOrchestrator(manager, store)

    with pytest.raises(AgentOrchestrationError):
        orchestrator.run("task", ("analyst", "reviewer"))

    run_id = store.list_runs()[0]["id"]
    failed = store.get_run(run_id)
    assert failed["steps"][0]["status"] == "succeeded"
    assert failed["steps"][0]["output_bytes"] == len(b"result-1")
    assert failed["steps"][1]["status"] == "failed"

    result = orchestrator.resume(run_id)
    assert [step.output for step in result.steps] == ["result-1", "result-3"]
    assert model.calls == 3
    assert store.get_run(run_id)["status"] == "succeeded"


def test_parallel_resume_keeps_successful_checkpoint_when_another_role_fails(tmp_path):
    from agents.run_store import AgentRunStore

    class PartiallyFlakyModel:
        def __init__(self):
            self.lock = threading.Lock()
            self.reviewer_calls = 0
            self.analyst_calls = 0

        def generate(self, messages):
            system = messages[0]["content"].casefold()
            if "recenzent" in system:
                with self.lock:
                    self.reviewer_calls += 1
                    call = self.reviewer_calls
                if call == 1:
                    raise RuntimeError("temporary reviewer failure")
                return "review completed"
            with self.lock:
                self.analyst_calls += 1
            return "analysis completed"

    model = PartiallyFlakyModel()
    manager = AgentManager(BaseAgent(model=model))
    for role in ("analyst", "reviewer"):
        manager.enable(role)
    store = AgentRunStore(tmp_path / "astra.db")
    orchestrator = AgentOrchestrator(manager, store)

    with pytest.raises(AgentOrchestrationError):
        orchestrator.run_parallel("task", ("analyst", "reviewer"))
    run_id = store.list_runs()[0]["id"]
    failed = store.get_run(run_id)
    assert failed["steps"][0]["status"] == "succeeded"
    assert failed["steps"][0]["output_bytes"] == len(b"analysis completed")
    assert failed["steps"][1]["status"] == "failed"

    result = orchestrator.resume(run_id)
    assert [step.output for step in result.steps] == ["analysis completed", "review completed"]
    assert model.analyst_calls == 1
    assert model.reviewer_calls == 2
