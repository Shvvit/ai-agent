from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import re
import threading
from dataclasses import dataclass
from typing import Callable, Literal

from agents.base import BaseAgent, UnconfiguredModel
from agents.errors import AgentBusyError, AgentError, AgentUnavailableError
from agents.planner import Planner
from tools.registry import ToolRegistry
from tools.tool_executor import ToolExecutor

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


_SPECIALIST_SYSTEM_PROMPTS = {
    "analyst": "Jesteś analitykiem Astry. Rozbijaj wymagania na fakty, założenia, ograniczenia i ryzyka. Nie wykonuj zmian i nie wymyślaj brakujących danych.",
    "coordinator": "Jesteś koordynatorem Astry. Porządkuj zakres, zależności i kolejność prac. Nie deklaruj wykonania działań, których nie wykonano.",
    "debugger": "Jesteś debuggerem Astry. Szukaj przyczyn źródłowych, rozróżniaj dowody od hipotez i proponuj minimalne poprawki z testami regresji.",
    "programmer": "Jesteś programistą Astry. Projektuj konkretne zmiany kodu, walidację, obsługę błędów i testy. Nie twierdź, że kod działa bez uruchomienia testów.",
    "researcher": "Jesteś researcherem Astry. Pracuj wyłącznie na dostarczonym kontekście i wiedzy, którą możesz uzasadnić. Nie fabrykuj źródeł ani cytowań.",
    "reviewer": "Jesteś niezależnym recenzentem Astry. Szukaj błędów, luk bezpieczeństwa, regresji i nieuzasadnionych twierdzeń. Bądź konkretny.",
    "tester": "Jesteś testerem Astry. Projektuj testy jednostkowe, integracyjne, bezpieczeństwa, awarii, kompatybilności i wydajności. Nie udawaj wykonania testów.",
}


class AgentManager:
    """Explicit local agent registry with bounded sequential and parallel orchestration."""

    def __init__(self, base_agent: BaseAgent | None = None, *, include_planned_roles: bool = True) -> None:
        if base_agent is not None and not isinstance(base_agent, BaseAgent):
            raise TypeError("base_agent musi być instancją BaseAgent.")
        if not isinstance(include_planned_roles, bool):
            raise ValueError("include_planned_roles musi być bool.")
        self._records: dict[str, _AgentRecord] = {}
        self._lock = threading.RLock()
        self._active_run_key: str | None = None
        self._sequence_lock = threading.RLock()
        self._sequence_active = False
        base = base_agent or BaseAgent()
        self._base_agent = base
        base_status: AgentStatus = "disabled" if isinstance(base.model, UnconfiguredModel) else "ready"
        self.register("general", "Agent ogólny", base, status=base_status,
                      description="Agent ogólny z ograniczonymi narzędziami workspace.",
                      capabilities=("workspace.read", "workspace.write", "validation"))
        self.register("planner", "Planista", Planner(base), status=base_status,
                      description="Tworzy plan; nie wykonuje planowanych działań.",
                      capabilities=("planning",))
        if include_planned_roles:
            for key, name, description in (
                ("analyst", "Analityk", "Analiza faktów, założeń, ograniczeń i ryzyk bez wykonywania zmian."),
                ("coordinator", "Koordynator", "Porządkowanie zakresu, zależności i kolejności prac."),
                ("debugger", "Debugger", "Diagnoza przyczyn źródłowych i minimalnych poprawek."),
                ("programmer", "Programista", "Projektowanie zmian kodu, walidacji i testów."),
                ("researcher", "Researcher", "Analiza dostarczonego kontekstu bez fabrykowania źródeł."),
                ("reviewer", "Recenzent", "Niezależny przegląd błędów, bezpieczeństwa i regresji."),
                ("tester", "Tester", "Projektowanie testów jednostkowych, integracyjnych i bezpieczeństwa."),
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
    _MAX_SEQUENCE_LENGTH = 3

    @classmethod
    def _normalize_task(cls, task: str) -> str:
        if not isinstance(task, str) or not task.strip():
            raise ValueError("Zadanie agenta nie może być puste.")
        task = task.strip()
        try:
            task_size = len(task.encode("utf-8"))
        except UnicodeEncodeError:
            raise ValueError("Zadanie zawiera nieprawidłowy tekst Unicode.") from None
        if task_size > cls._MAX_TASK_BYTES:
            raise ValueError("Zadanie przekracza limit 256 KiB.")
        return task

    @classmethod
    def _invoke_runner(cls, runner: object, task: str) -> str:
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
        if result_size > cls._MAX_RESULT_BYTES:
            raise AgentError("Wynik agenta przekracza limit 1 MiB.")
        return result

    def run(self, key: str, task: str) -> str:
        if not isinstance(key, str):
            raise TypeError("Klucz agenta musi być tekstem.")
        task = self._normalize_task(task)
        if not self._sequence_lock.acquire(blocking=False):
            raise AgentBusyError("Inny agent wykonuje już zadanie; spróbuj ponownie później.")
        try:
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
                return self._invoke_runner(runner, task)
            finally:
                with self._lock:
                    if self._active_run_key == key:
                        self._active_run_key = None
        finally:
            self._sequence_lock.release()

    def run_sequence(
        self,
        roles: tuple[str, ...],
        task: str,
        *,
        on_step_start: Callable[[str], None] | None = None,
        on_step_complete: Callable[[str, str], None] | None = None,
    ) -> tuple[str, ...]:
        """Run up to three ready roles sequentially as one non-interleavable unit."""
        if on_step_start is not None and not callable(on_step_start):
            raise TypeError("on_step_start musi być callable.")
        if on_step_complete is not None and not callable(on_step_complete):
            raise TypeError("on_step_complete musi być callable.")
        if not isinstance(roles, tuple) or not 1 <= len(roles) <= self._MAX_SEQUENCE_LENGTH:
            raise ValueError("Sekwencja musi zawierać od 1 do 3 ról.")
        if any(not isinstance(key, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{1,63}", key) for key in roles):
            raise ValueError("Każda rola musi mieć poprawny klucz o długości 2–64 znaków.")
        if len(set(roles)) != len(roles):
            raise ValueError("Sekwencja nie może zawierać powtórzonych ról.")
        task = self._normalize_task(task)
        if not self._sequence_lock.acquire(blocking=False):
            raise AgentBusyError("Inny agent wykonuje już zadanie; spróbuj ponownie później.")
        try:
            with self._lock:
                if self._sequence_active or self._active_run_key is not None:
                    raise AgentBusyError("Inne zadanie agenta jest już wykonywane.")
                for key in roles:
                    record = self._records.get(key)
                    if record is None:
                        raise KeyError(f"Nieznany agent Astra: {key}")
                    if record.info.status != "ready" or record.runner is None:
                        raise AgentUnavailableError(
                            f"Agent {key} jest niedostępny (status: {record.info.status})."
                        )
                self._sequence_active = True
            try:
                outputs = []
                for key in roles:
                    if on_step_start is not None:
                        on_step_start(key)
                    output = self.run(key, task)
                    outputs.append(output)
                    if on_step_complete is not None:
                        on_step_complete(key, output)
                return tuple(outputs)
            finally:
                with self._lock:
                    self._sequence_active = False
        finally:
            self._sequence_lock.release()

    def run_parallel(
        self,
        roles: tuple[str, ...],
        task: str,
        *,
        on_step_start: Callable[[str], None] | None = None,
        on_step_complete: Callable[[str, str], None] | None = None,
    ) -> tuple[str, ...]:
        """Run up to three independent, tool-free specialist agents concurrently."""
        if on_step_start is not None and not callable(on_step_start):
            raise TypeError("on_step_start musi być callable.")
        if on_step_complete is not None and not callable(on_step_complete):
            raise TypeError("on_step_complete musi być callable.")
        if not isinstance(roles, tuple) or not 1 <= len(roles) <= self._MAX_SEQUENCE_LENGTH:
            raise ValueError("Równoległa orkiestracja wymaga od 1 do 3 ról.")
        if any(not isinstance(key, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{1,63}", key) for key in roles):
            raise ValueError("Każda rola musi mieć poprawny klucz o długości 2–64 znaków.")
        if len(set(roles)) != len(roles):
            raise ValueError("Równoległa orkiestracja nie może zawierać powtórzonych ról.")
        task = self._normalize_task(task)
        if not self._sequence_lock.acquire(blocking=False):
            raise AgentBusyError("Inne zadanie agenta jest już wykonywane.")
        try:
            with self._lock:
                if self._sequence_active or self._active_run_key is not None:
                    raise AgentBusyError("Inne zadanie agenta jest już wykonywane.")
                selected: list[tuple[str, BaseAgent]] = []
                for key in roles:
                    record = self._records.get(key)
                    if record is None:
                        raise KeyError(f"Nieznany agent Astra: {key}")
                    if record.info.status != "ready" or record.runner is None:
                        raise AgentUnavailableError(
                            f"Agent {key} jest niedostępny (status: {record.info.status})."
                        )
                    if key in {"general", "planner"} or not isinstance(record.runner, BaseAgent):
                        raise AgentUnavailableError(
                            f"Agent {key} nie jest niezależnym agentem specjalistycznym."
                        )
                    if (
                        record.runner is self._base_agent
                        or type(record.runner.tools) is not ToolExecutor
                        or type(record.runner.tools.registry) is not ToolRegistry
                        or record.runner.tools.registry.definitions()
                    ):
                        raise AgentUnavailableError(
                            f"Agent {key} nie ma bezpiecznego, dokładnie pustego rejestru narzędzi."
                        )
                    selected.append((key, record.runner))
                if len({id(runner) for _, runner in selected}) != len(selected):
                    raise AgentUnavailableError("Równoległe role muszą mieć niezależne instancje agentów.")
                self._sequence_active = True
            try:
                with ThreadPoolExecutor(
                    max_workers=len(selected), thread_name_prefix="astra-specialist"
                ) as pool:
                    if on_step_start is not None:
                        for key, _ in selected:
                            on_step_start(key)
                    futures = {
                        pool.submit(self._invoke_runner, runner, task): key
                        for key, runner in selected
                    }
                    results = [None] * len(selected)
                    positions = {key: index for index, (key, _) in enumerate(selected)}
                    failure = None
                    for future in as_completed(futures):
                        key = futures[future]
                        try:
                            output = future.result()
                        except Exception as exc:
                            if failure is None:
                                failure = exc
                            continue
                        results[positions[key]] = output
                        if on_step_complete is not None:
                            try:
                                on_step_complete(key, output)
                            except Exception as exc:
                                if failure is None:
                                    failure = exc
                    if failure is not None:
                        raise failure
                    return tuple(results)
            finally:
                with self._lock:
                    self._sequence_active = False
        finally:
            self._sequence_lock.release()

    def disable(self, key: str) -> AgentInfo:
        if not isinstance(key, str):
            raise TypeError("Klucz agenta musi być tekstem.")
        with self._lock:
            record = self._records.get(key)
            if record is None:
                raise KeyError(f"Nieznany agent Astra: {key}")
            if record.info.status == "planned":
                raise AgentUnavailableError("Nie można wyłączyć roli, która nie została zaimplementowana.")
            if self._sequence_active or self._active_run_key == key:
                raise AgentBusyError("Nie można zmieniać stanu agenta podczas wykonywania zadania.")
            updated = AgentInfo(record.info.key, record.info.name, "disabled", record.info.description, record.info.capabilities)
            self._records[key] = _AgentRecord(updated, record.runner)
            return updated

    def enable(self, key: str) -> AgentInfo:
        if not isinstance(key, str):
            raise TypeError("Klucz agenta musi być tekstem.")
        with self._lock:
            if self._sequence_active or self._active_run_key is not None:
                raise AgentBusyError("Nie można zmieniać stanu agentów podczas wykonywania zadania.")
            record = self._records.get(key)
            if record is None:
                raise KeyError(f"Nieznany agent Astra: {key}")
            if record.info.status == "planned":
                prompt = _SPECIALIST_SYSTEM_PROMPTS.get(key)
                if prompt is None:
                    raise AgentUnavailableError("Ta rola nie ma przygotowanej implementacji.")
                if isinstance(self._base_agent.model, UnconfiguredModel):
                    raise AgentUnavailableError("AI Gateway jest wyłączony; skonfiguruj go osobno przed uruchomieniem agenta.")
                runner = BaseAgent(
                    model=self._base_agent.model,
                    system_prompt=prompt,
                    # Specialists analyze and review; they never receive workspace tools.
                    tools=ToolExecutor(
                        file_manager=self._base_agent.tools.files,
                        test_runner=self._base_agent.tools.tests,
                        registry=ToolRegistry(()),
                        audit_log=self._base_agent.tools.audit_log,
                        permission_policy=self._base_agent.tools.permission_policy,
                    ),
                    max_tool_calls=self._base_agent.max_tool_calls,
                    max_history_messages=self._base_agent.max_history_messages,
                )
            else:
                runner = record.runner
            if runner is None:
                raise AgentUnavailableError("Nie można włączyć roli bez implementacji.")
            model_owner = runner if isinstance(runner, BaseAgent) else getattr(runner, "agent", None)
            if isinstance(model_owner, BaseAgent) and isinstance(model_owner.model, UnconfiguredModel):
                raise AgentUnavailableError("AI Gateway jest wyłączony; skonfiguruj go osobno przed uruchomieniem agenta.")
            updated = AgentInfo(record.info.key, record.info.name, "ready", record.info.description, record.info.capabilities)
            self._records[key] = _AgentRecord(updated, runner)
            return updated
