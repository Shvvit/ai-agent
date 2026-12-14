from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from config.model_config import ModelConfig
from tools.tool_executor import ToolExecutor


class ModelNotConfiguredError(RuntimeError):
    """Raised when no paid remote model has been configured."""


class LanguageModel(Protocol):
    """Interfejs umożliwiający podłączanie zdalnych modeli AI."""

    def generate(self, messages: list[dict[str, str]]) -> str:
        ...


@dataclass
class UnconfiguredModel:
    """Bezpieczny tryb startowy, który nie wykonuje żadnych wywołań API."""

    config: ModelConfig = field(default_factory=ModelConfig.from_env)

    def generate(self, messages: list[dict[str, str]]) -> str:
        del messages
        raise ModelNotConfiguredError(
            "Model AI nie jest jeszcze skonfigurowany. "
            "Astra działa w trybie offline; nie wykonano żadnego wywołania API. "
            "Podłączenie modelu zostanie aktywowane po skonfigurowaniu "
            "klucza API i limitu kosztów."
        )


@dataclass
class BaseAgent:
    """Agent z historią rozmowy i zarządzanymi narzędziami lokalnymi."""

    model: LanguageModel = field(default_factory=UnconfiguredModel)
    system_prompt: str = (
        "Jesteś agentem Astra AI. Odpowiadasz po polsku. "
        "Nie twierdź, że wykonałeś działanie, którego nie wykonano i nie "
        "zweryfikowano. Nie obchodź ograniczeń bezpieczeństwa."
    )
    history: list[dict[str, str]] = field(default_factory=list)
    tools: ToolExecutor = field(default_factory=ToolExecutor)
    max_tool_calls: int = 5

    def run(self, task: str) -> str:
        task = task.strip()
        if not task:
            raise ValueError("Zadanie nie może być puste.")

        messages = [
            {"role": "system", "content": self.system_prompt},
            *self.history,
            {"role": "user", "content": task},
        ]
        answer = self.model.generate(messages)
        self.history.extend(
            [
                {"role": "user", "content": task},
                {"role": "assistant", "content": answer},
            ]
        )
        return answer
