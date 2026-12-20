from __future__ import annotations

import re
import threading
from dataclasses import dataclass
from typing import Callable, Literal

from agents.base import BaseAgent, UnconfiguredModel
from agents.errors import AgentBusyError, AgentError, AgentUnavailableError
from agents.planner import Planner

AgentStatus = Literal["ready", "disabled", "planned"]


@dataclass(frozen=True, slots=True)
class AgentInfo:
    key: str
    name: str
    status: AgentStatus
    description: str
    capabilities: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _AgentRecord:
    info: AgentInfo
    runner: object | Callable[[str], str] | None


class AgentManager:
    """Small explicit registry; unimplemented specialist roles stay unavailable."""

    def __init__(self, base_agent: BaseAgent | None = None, *, include_planned_roles: bool = True) -> None:
        if base_agent is not None and not isinstance(base_agent, BaseAgent):
            raise TypeError("base_agent musi być instancją BaseAgent.")
        if not isinstance(include_planned_roles, bool):
            raise ValueError("include_planned_roles musi być bool.")
        self._records: dict[str, _AgentRecord] = {}
        self._lock = threading.RLock()
        self._active_run_key: str | None = None
        base = base_agent or BaseAgent()
        base_status: AgentStatus = "disabled" if isinstance(base.model, UnconfiguredModel) else "ready"
        self.register("general", "Agent ogólny", base, status=base_status,
                      description="Agent ogólny z ograniczonymi narzędziami workspace.",
                      capabilities=("workspace.read", "workspace.write", "validation"))
        self.register("planner", "Planista", Planner(base), status=base_status,
                      description="Tworzy plan; nie wykonuje planowanych działań.",
                      capabilities=("planning",))
        if include_planned_roles:
            for key, name, description in (
                ("analyst", "Analityk", "Rola analityczna — implementacja planowana."),
                ("coordinator", "Koordynator", "Koordynacja wielu agentów — implementacja planowana."),
                ("debugger", "Debugger", "Diagnostyka błędów — implementacja planowana."),
                ("programmer", "Programista", "Implementacja kodu — implementacja planowana."),
                ("researcher", "Researcher", "Badania — implementacja planowana."),
                ("reviewer", "Recenzent", "Przegląd jakości — implementacja planowana."),
                ("tester", "Tester", "Specjalistyczne testowanie — implementacja planowana."),
            ):
                self.register(key, name, None, status="planned", description=description)

    def register(self, key: str, name: str, runner: object | Callable[[str], str] | None, *,
                 status: AgentStatus = "ready", description: str = "",
                 capabilities: tuple[str, ...] = ()) -> AgentInfo:
        if not isinstance(key, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{1,63}", key):
            raise ValueError("Klucz agenta musi mieć 2–64 znaków i format [a-z][a-z0-9_-].")
        if not isinstance(name, str) or not name.strip() or len(name) > 80:
            raise ValueError("Nazwa agenta jest pusta lub zbyt długa.")
        if not isinstance(status, str) or status not in {"ready", "disabled", "planned"}:
            raise ValueError("Nieprawidłowy status agenta.")
        if not isinstance(description, str) or len(description) > 300:
            raise ValueError("Opis agenta jest nieprawidłowy.")
        if not isinstance(capabilities, tuple) or len(capabilities) > 32 or any(not isinstance(item, str) or not item or len(item) > 64 for item in capabilities):
            raise ValueError("Lista capabilities jest nieprawidłowa.")
        if status == "planned" and runner is not None:
            raise ValueError("Agent planowany nie może mieć runnera.")
        if status != "planned" and runner is None:
            raise ValueError("Agent aktywny lub wyłączony musi mieć runnera.")
        if runner is not None and not (callable(runner) or callable(getattr(runner, "run", None)) or callable(getattr(runner, "create_plan", None))):
            raise TypeError("Runner agenta musi być callable albo udostępniać run/create_plan.")
        info = AgentInfo(key, name.strip(), status, description.strip(), capabilities)
        with self._lock:
            if key in self._records:
                raise ValueError(f"Agent jest już zarejestrowany: {key}")
            self._records[key] = _AgentRecord(info, runner)
        return info

    def list_agents(self) -> tuple[AgentInfo, ...]:
        with self._lock:
            return tuple(record.info for record in self._records.values())

    def get(self, key: str) -> AgentInfo:
        if not isinstance(key, str):
            raise TypeError("Klucz agenta musi być tekstem.")
        with self._lock:
            try:
                return self._records[key].info
            except KeyError:
                raise KeyError(f"Nieznany agent Astra: {key}") from None

    _MAX_TASK_BYTES = 256 * 1024
    _MAX_RESULT_BYTES = 1024 * 1024

    def run(self, key: str, task: str) -> str:
        if not isinstance(task, str) or not task.strip():
            raise ValueError("Zadanie agenta nie może być puste.")
        if not isinstance(key, str):
            raise TypeError("Klucz agenta musi być tekstem.")
        task = task.strip()
        try:
            task_size = len(task.encode("utf-8"))
        except UnicodeEncodeError:
            raise ValueError("Zadanie zawiera nieprawidłowy tekst Unicode.") from None
        if task_size > self._MAX_TASK_BYTES:
            raise ValueError("Zadanie przekracza limit 256 KiB.")
        with self._lock:
            record = self._records.get(key)
            if record is None:
                raise KeyError(f"Nieznany agent Astra: {key}")
            if record.info.status != "ready" or record.runner is None:
                raise AgentUnavailableError(f"Agent {key} jest niedostępny (status: {record.info.status}).")
            if self._active_run_key is not None:
                raise AgentBusyError("Inny agent wykonuje już zadanie; spróbuj ponownie później.")
            self._active_run_key = key
            runner = record.runner
        try:
            if callable(getattr(runner, "run", None)):
                result = runner.run(task)
            elif callable(getattr(runner, "create_plan", None)):
                result = runner.create_plan(task)
            else:
                result = runner(task)  # type: ignore[operator]
            if not isinstance(result, str):
                raise AgentError("Agent zwrócił wynik inny niż tekst.")
            try:
                result_size = len(result.encode("utf-8"))
            except UnicodeEncodeError:
                raise AgentError("Agent zwrócił nieprawidłowy tekst Unicode.") from None
            if result_size > self._MAX_RESULT_BYTES:
                raise AgentError("Wynik agenta przekracza limit 1 MiB.")
            return result
        finally:
            with self._lock:
                if self._active_run_key == key:
                    self._active_run_key = None

    def disable(self, key: str) -> AgentInfo:
        if not isinstance(key, str):
            raise TypeError("Klucz agenta musi być tekstem.")
        with self._lock:
            record = self._records.get(key)
            if record is None:
                raise KeyError(f"Nieznany agent Astra: {key}")
            if record.info.status == "planned":
                raise AgentUnavailableError("Nie można wyłączyć roli, która nie została zaimplementowana.")
            if self._active_run_key == key:
                raise AgentBusyError("Nie można wyłączyć agenta podczas wykonywania jego zadania.")
            updated = AgentInfo(record.info.key, record.info.name, "disabled", record.info.description, record.info.capabilities)
            self._records[key] = _AgentRecord(updated, record.runner)
            return updated

    def enable(self, key: str) -> AgentInfo:
        if not isinstance(key, str):
            raise TypeError("Klucz agenta musi być tekstem.")
        with self._lock:
            record = self._records.get(key)
            if record is None:
                raise KeyError(f"Nieznany agent Astra: {key}")
            if record.info.status == "planned" or record.runner is None:
                raise AgentUnavailableError("Nie można włączyć roli bez implementacji.")
            model_owner = record.runner if isinstance(record.runner, BaseAgent) else getattr(record.runner, "agent", None)
            if isinstance(model_owner, BaseAgent) and isinstance(model_owner.model, UnconfiguredModel):
                raise AgentUnavailableError("AI Gateway jest wyłączony; skonfiguruj go osobno przed uruchomieniem agenta.")
            updated = AgentInfo(record.info.key, record.info.name, "ready", record.info.description, record.info.capabilities)
            self._records[key] = _AgentRecord(updated, record.runner)
            return updated
