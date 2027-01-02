from __future__ import annotations

import argparse
import logging
import signal
import threading
import time
from collections.abc import Callable
from typing import Any

from automation.scheduler import PersistentScheduler
from automation.recipes import CsvReportAutomation
from core.paths import get_data_dir, get_workspace_dir
from agents.base import BaseAgent
from tools.file_manager import FileManager
from tools.tool_executor import ToolExecutor
from storage.task_store import TaskStore
from security.audit import AuditLog
from core.engine import AgentEngine
from core.event_bus import EventBus
from security.execution_gate import ExecutionGateError
from storage.workspace_store import WorkspaceStore


class SchedulerWorker:
    """Long-running cross-platform worker for persistent scheduled jobs."""

    def __init__(
        self,
        scheduler: PersistentScheduler | None = None,
        *,
        engine: AgentEngine | None = None,
        poll_seconds: float = 2.0,
        batch_size: int = 10,
        logger: logging.Logger | None = None,
        csv_automation: CsvReportAutomation | None = None,
        event_bus: EventBus | None = None,
    ) -> None:
        if not 0.2 <= poll_seconds <= 60:
            raise ValueError("poll_seconds musi wynosić 0.2–60.")
        if not 1 <= batch_size <= 100:
            raise ValueError("batch_size musi wynosić 1–100.")
        self.scheduler = scheduler or PersistentScheduler()
        self.engine = engine
        self.poll_seconds = poll_seconds
        self.batch_size = batch_size
        self.logger = logger or logging.getLogger("astra.worker")
        self.csv_automation = csv_automation or CsvReportAutomation()
        self.event_bus = event_bus
        self._memory_store: WorkspaceStore | None = None
        self._next_memory_purge_at = 0.0
        self.handlers: dict[str, Callable[[dict[str, Any]], None]] = {
            "agent_task": self._run_agent_task,
            "csv_report": self._run_csv_report,
        }

    def _run_agent_task(self, payload: dict[str, Any]) -> None:
        task = payload.get("task")
        if not isinstance(task, str) or not task.strip() or len(task) > 20_000:
            raise ValueError("Zaplanowane zadanie ma nieprawidłową treść.")
        if self.engine is None:
            database = get_data_dir() / "astra.db"
            workspace = get_workspace_dir()
            self.engine = AgentEngine(agent=BaseAgent(tools=ToolExecutor(FileManager(workspace))), task_store=TaskStore(database), audit=AuditLog(database))
        result = self.engine.run(task)
        if not getattr(result, "success", True):
            raise RuntimeError("Agent nie potwierdził poprawnego wykonania zadania.")

    def _run_csv_report(self, payload: dict[str, Any]) -> None:
        self.csv_automation.run(payload)

    def _purge_expired_memory_if_due(self) -> None:
        """Purge expired local project memories at startup and at most daily."""
        if not isinstance(self.scheduler, PersistentScheduler):
            return
        now = time.monotonic()
        if now < self._next_memory_purge_at:
            return
        try:
            if self._memory_store is None:
                self._memory_store = WorkspaceStore(self.scheduler.path)
            purged = self._memory_store.purge_expired_memory()
        except Exception as exc:
            # Cleanup is best-effort and must not stop unrelated scheduled jobs.
            self._next_memory_purge_at = now + min(300.0, max(30.0, self.poll_seconds * 10))
            self.logger.warning("Expired-memory cleanup failed (%s)", type(exc).__name__)
            return
        self._next_memory_purge_at = now + 86_400.0
        if purged:
            self._publish_lifecycle("automation.memory.expired_purged", {"count": purged})

    def run_once(self) -> int:
        self._purge_expired_memory_if_due()
        return self.scheduler.run_due(self.handlers, limit=self.batch_size)

    def _publish_lifecycle(self, name: str, payload: dict[str, Any]) -> None:
        if self.event_bus is not None:
            try:
                self.event_bus.publish(name, payload)
            except Exception as exc:
                # Observability must never terminate the scheduler worker or leak error details.
                self.logger.warning("Could not publish scheduler lifecycle event (%s)", type(exc).__name__)

    def run_forever(self, stop_event: threading.Event) -> None:
        self.logger.info("Astra scheduler worker started; poll interval %.1fs", self.poll_seconds)
        self._publish_lifecycle("automation.worker.started", {"poll_seconds": self.poll_seconds})
        try:
            while not stop_event.is_set():
                try:
                    processed = self.run_once()
                    if processed:
                        self._publish_lifecycle("automation.worker.batch_completed", {"processed": processed})
                except ExecutionGateError:
                    # Emergency pause is an expected operator state, not a worker failure.
                    pass
                except Exception as exc:
                    self._publish_lifecycle("automation.worker.poll_failed", {"error_type": type(exc).__name__[:80]})
                    self.logger.error("Scheduler polling failed; worker will retry (%s)", type(exc).__name__)
                stop_event.wait(self.poll_seconds)
        finally:
            self._publish_lifecycle("automation.worker.stopped", {})
            self.logger.info("Astra scheduler worker stopped")


def main() -> None:
    parser = argparse.ArgumentParser(description="Astra AI persistent scheduler worker")
    parser.add_argument("--poll-seconds", type=float, default=2.0)
    parser.add_argument("--batch-size", type=int, default=10)
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    stop_event = threading.Event()

    def request_stop(signum: int, frame: object) -> None:
        stop_event.set()

    signal.signal(signal.SIGINT, request_stop)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, request_stop)

    scheduler = PersistentScheduler(get_data_dir() / "astra.db")
    csv_automation = CsvReportAutomation(get_workspace_dir())
    worker = SchedulerWorker(
        scheduler, poll_seconds=args.poll_seconds, batch_size=args.batch_size,
        csv_automation=csv_automation,
    )
    try:
        worker.run_forever(stop_event)
    except KeyboardInterrupt:
        stop_event.set()


if __name__ == "__main__":
    main()
