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
