from __future__ import annotations

from dataclasses import dataclass
import re
import threading

from agents.errors import AgentError
from agents.manager import AgentManager
from agents.run_store import AgentRunStore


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
    run_id: str | None = None


class AgentOrchestrator:
    """Bounded sequential or parallel specialist review using the configured model."""

    MAX_ROLES = 3
    MAX_TOTAL_OUTPUT_BYTES = 3 * 1024 * 1024 + 4096

    def __init__(self, manager: AgentManager, store: AgentRunStore | None = None) -> None:
        if not isinstance(manager, AgentManager):
            raise TypeError("manager musi być instancją AgentManager.")
        if store is not None and not isinstance(store, AgentRunStore):
            raise TypeError("store musi być instancją AgentRunStore.")
        self.manager = manager
        self.store = store

    def _execute_roles(
        self, run_id: str, lease_token: str, roles: tuple[str, ...], task: str, *, parallel: bool
    ) -> tuple[str, ...]:
        """Run roles with durable step checkpoints and a periodic local lease heartbeat."""
        persistence_failed = threading.Event()
        stop_heartbeat = threading.Event()

        def on_step_start(role: str) -> None:
            try:
                self.store.start_step(run_id, role, lease_token=lease_token)
            except Exception:
                persistence_failed.set()
                raise

        def on_step_complete(role: str, output: str) -> None:
            try:
                self.store.finish_step(run_id, role, output, lease_token=lease_token)
            except Exception:
                persistence_failed.set()
                raise

        def heartbeat() -> None:
            while not stop_heartbeat.wait(60):
                try:
                    self.store.heartbeat_run(run_id, lease_token=lease_token)
                except Exception:
                    persistence_failed.set()
                    return

        heartbeat_thread = threading.Thread(
            target=heartbeat, name="astra-orchestration-lease", daemon=True
        )
        heartbeat_thread.start()
        callbacks = {
            "on_step_start": on_step_start,
            "on_step_complete": on_step_complete,
        }
        try:
            outputs = (
                self.manager.run_parallel(roles, task, **callbacks)
                if parallel else self.manager.run_sequence(roles, task, **callbacks)
            )
        except Exception:
            if persistence_failed.is_set():
                raise AgentOrchestrationError("persistence_failed") from None
            raise
        finally:
            stop_heartbeat.set()
            heartbeat_thread.join(timeout=6)
        if persistence_failed.is_set():
            raise AgentOrchestrationError("persistence_failed")
        return outputs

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
        mode = "parallel" if parallel else "sequential"
        lease_token = None
        try:
            run_id = self.store.start_run(
                task, roles, mode, tuple(info.name for info in infos)
            ) if self.store is not None else None
            if run_id is not None:
                lease_token = self.store.get_lease_token(run_id)
        except Exception:
            raise AgentOrchestrationError("persistence_failed") from None
        try:
            outputs = self._execute_roles(run_id, lease_token, roles, task, parallel=parallel) if run_id is not None else (
                self.manager.run_parallel(roles, task)
                if parallel else self.manager.run_sequence(roles, task)
            )
        except AgentOrchestrationError as exc:
            code = exc.code
            if run_id is not None:
                self.store.fail_run(run_id, code, lease_token=lease_token)
            raise
        except Exception:
            code = "agent_parallel_failed" if parallel else "agent_sequence_failed"
            if run_id is not None:
                self.store.fail_run(run_id, code, lease_token=lease_token)
            raise AgentOrchestrationError(code) from None

        steps = []
        total_bytes = 0
        for info, output in zip(infos, outputs):
            output_bytes = len(output.encode("utf-8"))
            total_bytes += output_bytes
            if total_bytes > self.MAX_TOTAL_OUTPUT_BYTES:
                if run_id is not None:
                    self.store.fail_run(run_id, "aggregate_output_limit", lease_token=lease_token)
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
            if run_id is not None:
                self.store.fail_run(run_id, "aggregate_output_limit", lease_token=lease_token)
            raise AgentOrchestrationError("aggregate_output_limit")
        if run_id is not None:
            try:
                self.store.finish_run(run_id, tuple(step.output for step in steps), rendered, lease_token=lease_token)
            except Exception:
                self.store.fail_run(run_id, "persistence_failed", lease_token=lease_token)
                raise AgentOrchestrationError("persistence_failed") from None
        return AgentOrchestrationResult(tuple(steps), rendered, run_id)

    def run(self, task: str, roles: tuple[str, ...]) -> AgentOrchestrationResult:
        """Run specialist roles one after another, passing the same task."""
        return self._run(task, roles, parallel=False)

    def run_parallel(self, task: str, roles: tuple[str, ...]) -> AgentOrchestrationResult:
        """Run independent, tool-free specialist roles concurrently."""
        return self._run(task, roles, parallel=True)

    def resume(self, run_id: str) -> AgentOrchestrationResult:
        """Retry an interrupted/failed specialist run from its stored local task."""
        if self.store is None:
            raise ValueError("Persistent orchestration storage is not configured.")
        lease_token = None
        try:
            record = self.store.prepare_resume(run_id)
            lease_token = record["lease_token"]
            roles = record["roles"]
            infos = tuple(self.manager.get(role) for role in roles)
        except KeyError:
            self.store.fail_run(run_id, "agent_unavailable", lease_token=lease_token)
            raise AgentOrchestrationError("agent_unavailable") from None
        except ValueError:
            raise
        except Exception:
            self.store.fail_run(run_id, "persistence_or_registry_error", lease_token=lease_token)
            raise AgentOrchestrationError("persistence_or_registry_error") from None
        if any(info.key in {"general", "planner"} or info.capabilities for info in infos):
            self.store.fail_run(run_id, "resume_not_safe", lease_token=lease_token)
            raise AgentOrchestrationError("resume_not_safe")
        parallel = record["mode"] == "parallel"
        stored_steps = record["steps"]
        output_by_role = {
            step["agent_key"]: step["output"]
            for step in stored_steps
            if step["status"] == "succeeded" and isinstance(step["output"], str)
        }
        pending_roles = tuple(
            role for role, step in zip(roles, stored_steps)
            if step["status"] != "succeeded"
        )
        try:
            if pending_roles:
                pending_outputs = self._execute_roles(
                    run_id, lease_token, pending_roles, record["task"], parallel=parallel
                )
                output_by_role.update(zip(pending_roles, pending_outputs))
        except AgentOrchestrationError as exc:
            self.store.fail_run(run_id, exc.code, lease_token=lease_token)
            raise
        except Exception:
            code = "agent_parallel_failed" if parallel else "agent_sequence_failed"
            self.store.fail_run(run_id, code, lease_token=lease_token)
            raise AgentOrchestrationError(code) from None
        steps = []
        total_bytes = 0
        for info in infos:
            output = output_by_role.get(info.key)
            if not isinstance(output, str):
                self.store.fail_run(run_id, "checkpoint_missing", lease_token=lease_token)
                raise AgentOrchestrationError("checkpoint_missing")
            output_bytes = len(output.encode("utf-8"))
            total_bytes += output_bytes
            if output_bytes > self.manager._MAX_RESULT_BYTES or total_bytes > self.MAX_TOTAL_OUTPUT_BYTES:
                self.store.fail_run(run_id, "aggregate_output_limit", lease_token=lease_token)
                raise AgentOrchestrationError("aggregate_output_limit")
            steps.append(AgentOrchestrationStep(info.key, info.name, output, output_bytes))
        rendered = "\n\n".join(f"## {step.agent_name}\n{step.output}" for step in steps)
        if len(rendered.encode("utf-8")) > self.MAX_TOTAL_OUTPUT_BYTES:
            self.store.fail_run(run_id, "aggregate_output_limit", lease_token=lease_token)
            raise AgentOrchestrationError("aggregate_output_limit")
        try:
            self.store.finish_run(run_id, tuple(step.output for step in steps), rendered, lease_token=lease_token)
        except Exception:
            self.store.fail_run(run_id, "persistence_failed", lease_token=lease_token)
            raise AgentOrchestrationError("persistence_failed") from None
        return AgentOrchestrationResult(tuple(steps), rendered, run_id)

