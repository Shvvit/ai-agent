from __future__ import annotations

from dataclasses import dataclass

from agents.base import BaseAgent


@dataclass
class Planner:
    """Tworzy uporządkowany plan realizacji zadania."""

    agent: BaseAgent

    MAX_TASK_BYTES = 255 * 1024

    def create_plan(self, task: str) -> str:
        if not isinstance(task, str):
            raise TypeError("Zadanie planisty musi być tekstem.")
        task = task.strip()
        if not task:
            raise ValueError("Zadanie nie może być puste.")
        try:
            task_size = len(task.encode("utf-8"))
        except UnicodeEncodeError:
            raise ValueError("Zadanie zawiera nieprawidłowy tekst Unicode.") from None
        if task_size > self.MAX_TASK_BYTES:
            raise ValueError("Zadanie przekracza limit 255 KiB.")

        prompt = (
            "Przygotuj plan realizacji poniższego zadania.\n"
            "Podziel je na ponumerowane kroki.\n"
            "Każdy krok powinien mieć konkretny rezultat.\n"
            "Uwzględnij sposób sprawdzenia, czy zadanie się udało.\n"
            "Na tym etapie tylko planuj — niczego nie wykonuj.\n\n"
            f"ZADANIE:\n{task}"
        )

        return self.agent.run(prompt)
