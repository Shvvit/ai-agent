from __future__ import annotations

import pytest

from agents.base import BaseAgent, UnconfiguredModel
from agents.errors import AgentUnavailableError
from agents.manager import AgentManager
from agents.orchestrator import AgentOrchestrationError, AgentOrchestrator
from agents.run_store import AgentRunStore


class FakeModel:
    def generate(self, messages):
        return "specialist result"


def test_specialist_roles_are_materialized_with_the_same_model_and_no_tools():
    base = BaseAgent(model=FakeModel())
    manager = AgentManager(base)
    assert manager.get("analyst").status == "planned"

    enabled = manager.enable("analyst")
    runner = manager._records["analyst"].runner

    assert enabled.status == "ready"
    assert isinstance(runner, BaseAgent)
    assert runner is not base
    assert runner.model is base.model
    assert runner.tools is not base.tools
    assert runner.tools.registry.definitions() == []
    assert runner.tools.files is base.tools.files
    assert "analitykiem" in runner.system_prompt
    assert manager.run("analyst", "Przeanalizuj wymagania") == "specialist result"


def test_specialist_roles_stay_unavailable_without_configured_gateway():
    manager = AgentManager(BaseAgent(model=UnconfiguredModel()))
    with pytest.raises(AgentUnavailableError, match="AI Gateway"):
        manager.enable("analyst")
    assert manager.get("analyst").status == "planned"


def test_specialist_can_be_disabled_and_reenabled_without_new_model():
    base = BaseAgent(model=FakeModel())
    manager = AgentManager(base)
    manager.enable("reviewer")
    runner = manager._records["reviewer"].runner
    assert manager.disable("reviewer").status == "disabled"
    assert manager.enable("reviewer").status == "ready"
    assert manager._records["reviewer"].runner is runner
    assert runner.model is base.model


def test_orchestrator_runs_ready_roles_sequentially_and_returns_bounded_steps():
    calls = []

    def make_runner(key):
        def run(task):
            calls.append((key, task))
            return f"{key} reviewed"
        return run

    manager = AgentManager(BaseAgent(model=UnconfiguredModel()), include_planned_roles=False)
    manager.register("analyst", "Analityk", make_runner("analyst"))
    manager.register("reviewer", "Recenzent", make_runner("reviewer"))
    result = AgentOrchestrator(manager).run("Zaprojektuj moduł", ("analyst", "reviewer"))

    assert [step.agent_key for step in result.steps] == ["analyst", "reviewer"]
    assert [item[0] for item in calls] == ["analyst", "reviewer"]
    assert all(item[1] == "Zaprojektuj moduł" for item in calls)
    assert "Analityk" in result.output and "Recenzent" in result.output
    assert all(step.output_bytes > 0 for step in result.steps)


def test_orchestrator_preflights_all_roles_before_running_any(tmp_path):
    calls = []
    manager = AgentManager(BaseAgent(model=UnconfiguredModel()), include_planned_roles=False)
    manager.register("ready", "Ready", lambda task: calls.append(task) or "ok")
    manager.register("disabled", "Disabled", lambda task: "never", status="disabled")

    with pytest.raises(AgentOrchestrationError) as error:
        AgentOrchestrator(manager).run("task", ("ready", "disabled"))
    assert error.value.code == "agent_sequence_failed"
    assert calls == []


@pytest.mark.parametrize("roles", [
    (),
    ("same", "same"),
    ("a", "b", "c", "d"),
    ["a", "b"],
])
def test_orchestrator_rejects_invalid_role_sequences(roles):
    manager = AgentManager(BaseAgent(model=UnconfiguredModel()), include_planned_roles=False)
    with pytest.raises(ValueError):
        AgentOrchestrator(manager).run("task", roles)


def test_manager_sequence_releases_lock_after_runner_failure():
    calls = []

    def first(task):
        calls.append("first")
        raise RuntimeError("private failure")

    manager = AgentManager(BaseAgent(model=UnconfiguredModel()), include_planned_roles=False)
    manager.register("first", "First", first)
    manager.register("second", "Second", lambda task: "ok")
    with pytest.raises(RuntimeError, match="private failure"):
        manager.run_sequence(("first", "second"), "task")
    assert manager.run("second", "retry") == "ok"
    assert calls == ["first"]


def test_enabled_specialist_descriptions_reflect_implemented_scope():
    class Model:
        def generate(self, messages):
            return "ok"

    manager = AgentManager(BaseAgent(model=Model()))
    for role in ("analyst", "coordinator", "debugger", "programmer", "researcher", "reviewer", "tester"):
        info = manager.enable(role)
        assert info.status == "ready"
        assert "planowana" not in info.description
        assert info.description


def test_orchestrator_persists_run_with_current_lease_token(tmp_path):
    manager = AgentManager(BaseAgent(model=UnconfiguredModel()), include_planned_roles=False)
    manager.register("analyst", "Analityk", lambda task: "analysis")
    store = AgentRunStore(tmp_path / "astra.db")

    result = AgentOrchestrator(manager, store).run("task", ("analyst",))

    assert result.run_id is not None
    assert store.get_run(result.run_id)["status"] == "succeeded"


def test_orchestrator_resume_uses_rotated_lease_token_and_preserves_checkpoint(tmp_path):
    calls = []
    manager = AgentManager(BaseAgent(model=UnconfiguredModel()), include_planned_roles=False)
    manager.register("analyst", "Analityk", lambda task: calls.append("analyst") or "unexpected")
    manager.register("reviewer", "Recenzent", lambda task: calls.append("reviewer") or "reviewed")
    store = AgentRunStore(tmp_path / "astra.db")
    run_id = store.start_run(
        "task", ("analyst", "reviewer"), "sequential", ("Analityk", "Recenzent")
    )
    old_token = store.get_lease_token(run_id)
    store.start_step(run_id, "analyst", lease_token=old_token)
    store.finish_step(run_id, "analyst", "checkpointed", lease_token=old_token)
    store.fail_run(run_id, "simulated_interruption", lease_token=old_token)

    result = AgentOrchestrator(manager, store).resume(run_id)

    assert calls == ["reviewer"]
    assert [step.output for step in result.steps] == ["checkpointed", "reviewed"]
    assert store.get_run(run_id)["status"] == "succeeded"



def test_parallel_orchestration_runs_independent_tool_free_specialists_concurrently():
    import threading

    barrier = threading.Barrier(2)

    class ParallelModel:
        def generate(self, messages):
            barrier.wait(timeout=3)
            return "parallel specialist result"

    manager = AgentManager(BaseAgent(model=ParallelModel()))
    manager.enable("analyst")
    manager.enable("reviewer")
    result = AgentOrchestrator(manager).run_parallel("Review this task", ("analyst", "reviewer"))

    assert [step.agent_key for step in result.steps] == ["analyst", "reviewer"]
    assert all(step.output == "parallel specialist result" for step in result.steps)


def test_parallel_orchestration_rejects_general_agent_before_execution():
    manager = AgentManager(BaseAgent(model=FakeModel()))
    manager.enable("analyst")
    with pytest.raises(AgentOrchestrationError) as error:
        AgentOrchestrator(manager).run_parallel("task", ("general", "analyst"))
    assert error.value.code == "agent_parallel_failed"



def test_parallel_failure_waits_for_sibling_and_releases_manager_lock():
    import threading
    import time

    sibling_finished = threading.Event()

    class FailingModel:
        def generate(self, messages):
            raise RuntimeError("synthetic specialist failure")

    class SlowModel:
        def generate(self, messages):
            time.sleep(0.05)
            sibling_finished.set()
            return "sibling finished"

    manager = AgentManager(BaseAgent(model=FakeModel()))
    manager.enable("analyst")
    manager.enable("reviewer")
    manager._records["analyst"].runner.model = FailingModel()
    manager._records["reviewer"].runner.model = SlowModel()

    with pytest.raises(AgentOrchestrationError) as error:
        AgentOrchestrator(manager).run_parallel("bounded test", ("analyst", "reviewer"))

    assert error.value.code == "agent_parallel_failed"
    assert sibling_finished.is_set()
    # The manager remains usable; no orphaned worker can overlap the next run.
    assert manager.run_parallel(("reviewer",), "retry") == ("sibling finished",)
