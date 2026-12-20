from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

from agents.base import BaseAgent
from agents.planner import Planner
from core.verifier import Verifier
from core.error_handler import ErrorHandler
from core.context import ExecutionContext, bind_execution_context
from core.event_bus import EventBus
from storage.task_store import TaskStore
from security.audit import AuditLog
from security.permissions import ToolPermissionPolicy
from security.execution_gate import ExecutionGate


@dataclass
class TaskResult:
    task: str
    plan: str
    answer: str
    success: bool
    verification: str
    attempts: int = 0


@dataclass
class AgentEngine:
    """Planuje zadania, zapisuje ich stan i weryfikuje rezultaty."""

    agent: BaseAgent = field(default_factory=BaseAgent)
    verifier: Verifier = field(default_factory=Verifier)
    max_repair_attempts: int = 3
    task_store: TaskStore = field(default_factory=TaskStore)
    audit: AuditLog = field(default_factory=AuditLog)
    event_bus: EventBus | None = None
    audit_tool_access: bool = True
    execution_gate: ExecutionGate | None = None

    def __post_init__(self) -> None:
        if isinstance(self.max_repair_attempts, bool) or not isinstance(self.max_repair_attempts, int) or not 0 <= self.max_repair_attempts <= 5:
            raise ValueError("max_repair_attempts musi mieścić się w zakresie 0–5.")
        if not isinstance(self.audit_tool_access, bool):
            raise ValueError("audit_tool_access musi być bool.")
        if self.execution_gate is None:
            database_path = getattr(self.task_store, "database_path", None)
            if database_path is not None:
                self.execution_gate = ExecutionGate(database_path)
        elif not isinstance(self.execution_gate, ExecutionGate):
            raise TypeError("execution_gate musi być ExecutionGate lub None.")
        # CLI and standalone worker engines share the task audit log with their
        # model-callable tools. Desktop defers injection until its Security gate.
        tool_executor = getattr(self.agent, "tools", None)
        if tool_executor is not None and hasattr(tool_executor, "permission_policy"):
            if tool_executor.permission_policy is None:
                # Model-callable workspace writes are denied by default in CLI and
                # worker engines; only an explicit interactive desktop policy can approve.
                tool_executor.permission_policy = ToolPermissionPolicy()
        if self.audit_tool_access and tool_executor is not None and hasattr(tool_executor, "audit_log"):
            if tool_executor.audit_log is None:
                tool_executor.audit_log = self.audit
        # Recover interrupted work before accepting new requests after a restart.
        self.task_store.recover_interrupted_tasks()

    def run(self, task: str) -> TaskResult:
        if self.execution_gate is not None:
            self.execution_gate.require_enabled()
        if not isinstance(task, str):
            raise TypeError("Zadanie musi być tekstem.")
        task = task.strip()
        if not task:
            raise ValueError("Zadanie nie może być puste.")
        if len(task.encode("utf-8")) > 65_536:
            raise ValueError("Zadanie przekracza limit 64 KiB.")

        record = self.task_store.create_task(task)
        self.audit.append("task.started", details={"task_id": record.id})
        self.task_store.transition(record.id, "running")
        self._publish_event("task.started", {"task_id": record.id})
        try:
            with bind_execution_context(ExecutionContext(task_id=record.id)):
                result = self._execute(task)
        except Exception as exc:
            error_info = ErrorHandler.classify(exc)
            self.task_store.transition(
                record.id,
                "failed",
                # Store only a stable safe code, never exception details.
                error=error_info.code,
            )
            try:
                self.audit.append("task.failed", details={"task_id": record.id, "error_code": error_info.code})
            except Exception:
                pass
            self._publish_event("task.failed", {"task_id": record.id, "error_code": error_info.code})
            raise

        self.task_store.transition(
            record.id,
            "succeeded" if result.success else "failed",
            result={
                "plan": result.plan,
                "answer": result.answer,
                "verification": result.verification,
                "success": result.success,
                "attempts": result.attempts,
            },
            error=None if result.success else result.verification,
        )
        self.audit.append("task.completed" if result.success else "task.verification_failed",
                          details={"task_id": record.id, "attempts": result.attempts})
        self._publish_event(
            "task.completed" if result.success else "task.verification_failed",
            {"task_id": record.id, "success": result.success, "attempts": result.attempts},
        )
        return result

    def _publish_event(self, name: str, payload: dict[str, object]) -> None:
        """Publish safe task metadata without making observability a task dependency."""
        if self.event_bus is None:
            return
        try:
            self.event_bus.publish(name, payload)
        except Exception as exc:
            logging.getLogger("astra.engine").warning(
                "Task lifecycle event publication failed (%s)", type(exc).__name__,
            )

    def _execute(self, task: str) -> TaskResult:
        plan = Planner(self.agent).create_plan(task)
        answer = self.agent.run(
            "Wykonaj zadanie za pomocą dostępnych narzędzi. "
            "Przeglądaj workspace przez list_files/read_file. "
            "Dla Python użyj validate_python_syntax, a dla statycznego HTML validate_static_html. "
            "Jeśli tworzysz kod, zapisz go w workspace i sprawdź składnię bez uruchamiania. "
            "Nie uruchamiaj kodu bez jawnej zgody i izolowanego executora. "
            "Nie twierdź, że coś działa, dopóki tego nie sprawdzisz.\n\n"
            f"ZADANIE:\n{task}\n\nPLAN:\n{plan}"
        )

        relative_path = self._requested_file_path(task)
        if relative_path is None:
            return TaskResult(
                task=task,
                plan=plan,
                answer=answer,
                success=False,
                verification=(
                    "Nie określono pliku, którego istnienie można "
                    "automatycznie sprawdzić."
                ),
            )

        file_result = self.verifier.file_exists(relative_path)
        if not file_result.success:
            return TaskResult(task, plan, answer, False, file_result.message)

        if relative_path.lower().endswith((".html", ".htm")):
            html_result = self.verifier.static_html(relative_path)
            if html_result.success:
                return TaskResult(task, plan, answer, True, html_result.message)
            file_manager = self.agent.tools.files
            last_message = html_result.message
            for attempt in range(self.max_repair_attempts):
                current_html = file_manager.read_file(relative_path)
                if len(current_html.encode("utf-8")) > 120_000:
                    last_message = "HTML przekracza bezpieczny limit 120 KB dla automatycznej poprawki; wymagana jest ręczna kontrola."
                    break
                answer = self.agent.run(
                    "Popraw statyczny HTML tak, aby przeszedł kontrolę jakości. "
                    "Zapisz poprawiony plik pod tą samą ścieżką i użyj validate_static_html. "
                    "Nie dodawaj skryptów, zewnętrznych zasobów ani niebezpiecznych URL.\n\n"
                    f"PLIK: {relative_path}\nKOD:\n{current_html}"
                    f"\n\nWYNIK KONTROLI:\n{last_message}"
                )
                html_result = self.verifier.static_html(relative_path)
                if html_result.success:
                    return TaskResult(task, plan, answer, True, html_result.message, attempts=attempt + 1)
                last_message = html_result.message
            return TaskResult(
                task, plan, answer, False,
                f"Statyczny HTML nie przeszedł kontroli po {self.max_repair_attempts} próbach: {last_message}",
                attempts=self.max_repair_attempts,
            )

        if relative_path.endswith(".py"):
            file_manager = self.agent.tools.files
            test_runner = self.agent.tools.tests
            last_output = ""
            for attempt in range(self.max_repair_attempts + 1):
                result = test_runner.run_python(relative_path)
                last_output = result.output
                if result.success:
                    return TaskResult(
                        task,
                        plan,
                        answer,
                        True,
                        (
                            result.output
                        ),
                        attempts=attempt,
                    )
                if attempt == self.max_repair_attempts:
                    break
                current_code = file_manager.read_file(relative_path)
                answer = self.agent.run(
                    "Popraw błąd w pliku Python. Zapisz poprawiony kod "
                    "w tym samym pliku, a potem pozwól ponownie go przetestować.\n\n"
                    f"PLIK: {relative_path}\nKOD:\n{current_code}"
                    f"\n\nWYNIK BŁĘDU:\n{last_output}"
                )
            return TaskResult(
                task,
                plan,
                answer,
                False,
                f"Program nadal nie przechodzi testu:\n{last_output}",
                attempts=self.max_repair_attempts,
            )

        return TaskResult(task, plan, answer, True, file_result.message)

    @staticmethod
    def _requested_file_path(task: str) -> str | None:
        match = re.search(
            r"(?:utwórz|stwórz|zapisz)\s+plik\s+"
            r"([A-Za-z0-9_.-]+(?:[/\\\\][A-Za-z0-9_.-]+)*)",
            task,
            flags=re.IGNORECASE,
        )
        return match.group(1) if match else None
