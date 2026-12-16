from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Protocol

from config.model_config import ModelConfig
from tools.tool_executor import ToolExecutor


class ModelNotConfiguredError(RuntimeError):
    """Raised when no paid remote model has been configured."""


class LanguageModel(Protocol):
    def generate(self, messages: list[dict[str, str]]) -> str: ...


@dataclass
class UnconfiguredModel:
    config: ModelConfig = field(default_factory=ModelConfig.from_env)

    def generate(self, messages: list[dict[str, str]]) -> str:
        del messages
        raise ModelNotConfiguredError(
            "Model AI nie jest jeszcze skonfigurowany. Astra działa offline; nie wykonano wywołania API."
        )


def default_model() -> LanguageModel:
    if os.getenv("AI_ENABLED", "false").strip().lower() in {"1", "true", "yes"}:
        from models.client import RemoteModelClient
        return RemoteModelClient()
    return UnconfiguredModel()


@dataclass
class BaseAgent:
    model: LanguageModel = field(default_factory=default_model)
    system_prompt: str = (
        "Jesteś agentem Astra AI. Odpowiadasz po polsku. "
        "Nie twierdź, że wykonałeś działanie, którego nie wykonano i nie "
        "zweryfikowano. Nie obchodź ograniczeń bezpieczeństwa."
    )
    history: list[dict[str, Any]] = field(default_factory=list)
    tools: ToolExecutor = field(default_factory=ToolExecutor)
    max_tool_calls: int = 5
    max_history_messages: int = 40

    def __post_init__(self) -> None:
        if isinstance(self.max_tool_calls, bool) or not isinstance(self.max_tool_calls, int) or not 1 <= self.max_tool_calls <= 32:
            raise ValueError("max_tool_calls musi mieścić się w zakresie 1–32.")
        if isinstance(self.max_history_messages, bool) or not isinstance(self.max_history_messages, int) or not 2 <= self.max_history_messages <= 100:
            raise ValueError("max_history_messages musi mieścić się w zakresie 2–100.")
        if not isinstance(self.history, list):
            raise ValueError("Historia agenta musi być listą wiadomości.")
        self._trim_history()

    def _trim_history(self) -> None:
        """Keep a bounded, even number of recent user/assistant messages."""
        # Drop a dangling final message first, then retain complete recent pairs.
        if len(self.history) % 2:
            self.history.pop()
        if len(self.history) > self.max_history_messages:
            self.history[:] = self.history[-self.max_history_messages:]

    @staticmethod
    def _tool_definitions() -> list[dict[str, Any]]:
        return [
            {"type": "function", "function": {
                "name": "list_files", "description": "Listuje ograniczoną liczbę elementów katalogu wewnątrz workspace; pomija pliki sekretów i bazy danych.",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"}, "limit": {"type": "integer", "minimum": 1, "maximum": 200}},
                    "required": ["path"], "additionalProperties": False}}},
            {"type": "function", "function": {
                "name": "read_file", "description": "Odczytuje tekstowy plik z workspace; dostęp do plików sekretów i baz danych jest zablokowany.",
                "parameters": {"type": "object", "properties": {"path": {"type": "string"}},
                    "required": ["path"], "additionalProperties": False}}},
            {"type": "function", "function": {
                "name": "write_file", "description": "Zapisuje tekstowy plik wewnątrz workspace; ścieżki sekretów są zablokowane.",
                "parameters": {"type": "object", "properties": {
                    "path": {"type": "string"}, "content": {"type": "string"}},
                    "required": ["path", "content"], "additionalProperties": False}}},
            {"type": "function", "function": {
                "name": "validate_python_syntax", "description": "Sprawdza składnię Python bez wykonywania kodu.",
                "parameters": {"type": "object", "properties": {"path": {"type": "string"}},
                    "required": ["path"], "additionalProperties": False}}},
            {"type": "function", "function": {
                "name": "validate_static_html", "description": "Uruchamia deterministyczną kontrolę struktury, dostępności i bezpieczeństwa statycznego HTML.",
                "parameters": {"type": "object", "properties": {"path": {"type": "string"}},
                    "required": ["path"], "additionalProperties": False}}},
        ]

    def run(self, task: str) -> str:
        if not isinstance(task, str):
            raise ValueError("Zadanie musi być tekstem.")
        task = task.strip()
        if not task:
            raise ValueError("Zadanie nie może być puste.")
        if len(task.encode("utf-8")) > 262_144:
            raise ValueError("Zadanie przekracza limit 256 KiB.")
        self._trim_history()
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": self.system_prompt},
            *self.history,
            {"role": "user", "content": task},
        ]
        tool_method = getattr(self.model, "generate_with_tools", None)
        if not callable(tool_method):
            answer = self.model.generate(messages)
        else:
            calls_used = 0
            for _ in range(self.max_tool_calls + 1):
                response = tool_method(messages, self._tool_definitions())
                calls = response.get("tool_calls") or []
                if not calls:
                    answer = response.get("content") or ""
                    if not isinstance(answer, str):
                        raise RuntimeError("Model zwrócił nieprawidłową treść.")
                    break
                messages.append({"role": "assistant", "content": response.get("content") or "", "tool_calls": calls})
                for call in calls:
                    calls_used += 1
                    if calls_used > self.max_tool_calls:
                        answer = "Zatrzymano zadanie po osiągnięciu limitu wywołań narzędzi."
                        break
                    try:
                        function = call["function"]
                        name = function["name"]
                        arguments = function.get("arguments", {})
                        if isinstance(arguments, str):
                            arguments = json.loads(arguments)
                        if not isinstance(arguments, dict):
                            raise ValueError("Argumenty narzędzia muszą być obiektem JSON.")
                        result = self.tools.execute(name, arguments)
                    except Exception as exc:
                        result = f"Błąd narzędzia: {type(exc).__name__}: {exc}"
                    messages.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": str(result)})
                else:
                    continue
                break
            else:
                answer = "Zatrzymano zadanie po osiągnięciu limitu wywołań narzędzi."
        self.history.extend([
            {"role": "user", "content": task},
            {"role": "assistant", "content": answer},
        ])
        self._trim_history()
        return answer
