from __future__ import annotations

from dataclasses import dataclass
import re

from agents.errors import AgentError
from agents.manager import AgentManager


class AgentOrchestrationError(AgentError):
    """Stable, non-sensitive failure for a multi-role execution."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(f"Agent orchestration failed ({code}).")


@dataclass(frozen=True, slots=True)
class AgentOrchestrationStep:
    agent_key: str
    agent_name: str
    output: str
    output_bytes: int


@dataclass(frozen=True, slots=True)
class AgentOrchestrationResult:
    steps: tuple[AgentOrchestrationStep, ...]
    output: str


class AgentOrchestrator:
    """Bounded sequential or parallel specialist review using the configured model."""

    MAX_ROLES = 3
    MAX_TOTAL_OUTPUT_BYTES = 3 * 1024 * 1024 + 4096

    def __init__(self, manager: AgentManager) -> None:
        if not isinstance(manager, AgentManager):
            raise TypeError("manager musi być instancją AgentManager.")
        self.manager = manager

    def _run(
        self, task: str, roles: tuple[str, ...], *, parallel: bool
    ) -> AgentOrchestrationResult:
        if not isinstance(task, str) or not task.strip():
            raise ValueError("Zadanie orkiestracji nie może być puste.")
        if not isinstance(roles, tuple) or not 1 <= len(roles) <= self.MAX_ROLES:
            raise ValueError("Orkiestracja wymaga od 1 do 3 ról.")
        if any(not isinstance(role, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{1,63}", role) for role in roles):
            raise ValueError("Klucze ról muszą mieć format [a-z][a-z0-9_-] i 2–64 znaki.")
        if len(set(roles)) != len(roles):
            raise ValueError("Role w orkiestracji muszą być unikalne.")

        infos = tuple(self.manager.get(role) for role in roles)
        try:
            outputs = (
                self.manager.run_parallel(roles, task)
                if parallel else self.manager.run_sequence(roles, task)
            )
        except Exception:
            code = "agent_parallel_failed" if parallel else "agent_sequence_failed"
            raise AgentOrchestrationError(code) from None

        steps = []
        total_bytes = 0
        for info, output in zip(infos, outputs):
            output_bytes = len(output.encode("utf-8"))
            total_bytes += output_bytes
            if total_bytes > self.MAX_TOTAL_OUTPUT_BYTES:
                raise AgentOrchestrationError("aggregate_output_limit")
            steps.append(AgentOrchestrationStep(
                agent_key=info.key,
                agent_name=info.name,
                output=output,
                output_bytes=output_bytes,
            ))
        rendered = "\n\n".join(
            f"## {step.agent_name}\n{step.output}" for step in steps
        )
        if len(rendered.encode("utf-8")) > self.MAX_TOTAL_OUTPUT_BYTES:
            raise AgentOrchestrationError("aggregate_output_limit")
        return AgentOrchestrationResult(tuple(steps), rendered)

    def run(self, task: str, roles: tuple[str, ...]) -> AgentOrchestrationResult:
        """Run specialist roles one after another, passing the same task."""
        return self._run(task, roles, parallel=False)

    def run_parallel(self, task: str, roles: tuple[str, ...]) -> AgentOrchestrationResult:
        """Run independent, tool-free specialist roles concurrently."""
        return self._run(task, roles, parallel=True)
