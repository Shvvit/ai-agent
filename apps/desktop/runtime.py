from __future__ import annotations

import threading
from pathlib import Path

from automation.worker import SchedulerWorker
from core.event_bus import EventBus
from core.module_runtime import ModuleAdapter, ModuleRuntime
from security.audit import AuditLog


class DesktopRuntimeController:
    """Own the real desktop core event journal, audit gate and scheduler worker."""

    def __init__(
        self, worker: SchedulerWorker, audit: AuditLog, data_dir: str | Path,
        *, worker_stop_timeout_seconds: float = 10.0, engines: tuple[object, ...] = (),
    ) -> None:
        if isinstance(worker_stop_timeout_seconds, bool) or not isinstance(worker_stop_timeout_seconds, (int, float)) or not 0.01 <= worker_stop_timeout_seconds <= 60:
            raise ValueError("worker_stop_timeout_seconds must be between 0.01 and 60 seconds.")
        self.worker_stop_timeout_seconds = float(worker_stop_timeout_seconds)
        self.worker = worker
        self.engines = tuple(engines)
        self.audit = audit
        self.data_dir = Path(data_dir).expanduser().resolve()
        self.event_bus: EventBus | None = None
        self.stop_event = threading.Event()
        self.thread: threading.Thread | None = None
        self.runtime = ModuleRuntime(
            adapters={
                "core": ModuleAdapter(self._start_core, self._stop_core),
                "security": ModuleAdapter(self._start_security, self._stop_security),
                "automation": ModuleAdapter(self._start_automation, self._stop_automation),
            },
            enabled_modules={"core", "security", "automation"},
        )
        self.worker.event_bus = None

    def _start_core(self) -> None:
        if self.event_bus is not None:
            return
        self.event_bus = EventBus(
            history_limit=256,
            journal_path=self.data_dir / "event-journal.sqlite3",
        )
        self.worker.event_bus = self.event_bus
        for engine in self.engines:
            if hasattr(engine, "event_bus"):
                engine.event_bus = self.event_bus
        if getattr(self.worker, "engine", None) is not None:
            self.worker.engine.event_bus = self.event_bus
        self.event_bus.publish("core.runtime.started", {"component": "desktop"})

    def _stop_core(self) -> None:
        if self.event_bus is None:
            return
        self.event_bus.publish("core.runtime.stopping", {"component": "desktop"})
        self.event_bus.close()
        self.event_bus = None
        self.worker.event_bus = None
        for engine in self.engines:
            if hasattr(engine, "event_bus"):
                engine.event_bus = None
        if getattr(self.worker, "engine", None) is not None:
            self.worker.engine.event_bus = None

    def _start_security(self) -> None:
        valid, checked, _reason = self.audit.verify()
        if not valid:
            raise RuntimeError("Audit integrity check failed.")
        self.audit.append("desktop.runtime.security.started", details={"verified_events": checked})

    def _stop_security(self) -> None:
        # Shutdown must release dependent services even if a later audit check
        # detects tampering; the startup gate already verified the chain.
        self.audit.append("desktop.runtime.security.stopped")

    def _start_automation(self) -> None:
        if self.thread is not None and self.thread.is_alive():
            return
        self.stop_event.clear()
        thread = threading.Thread(
            target=self.worker.run_forever,
            args=(self.stop_event,),
            name="astra-desktop-worker",
            daemon=True,
        )
        thread.start()
        self.thread = thread

    def _stop_automation(self) -> None:
        if self.thread is None:
            return
        self.stop_event.set()
        self.thread.join(timeout=self.worker_stop_timeout_seconds)
        if self.thread.is_alive():
            raise TimeoutError("Scheduler worker did not stop within the shutdown deadline.")
        self.thread = None

    def start(self) -> tuple[str, ...]:
        return self.runtime.start("automation")

    def stop(self) -> None:
        self.runtime.stop("automation")
        self.runtime.stop("security")
        self.runtime.stop("core")

    def health(self) -> dict[str, object]:
        result = self.runtime.health()
        result["event_history_size"] = len(self.event_bus.history(limit=256)) if self.event_bus else 0
        return result
