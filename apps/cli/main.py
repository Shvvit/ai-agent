from __future__ import annotations

import os
from pathlib import Path

from agents.base import ModelNotConfiguredError
from config.model_config import ModelConfig
from core.engine import AgentEngine


def _print_status() -> None:
    config = ModelConfig.from_env()
    key_present = bool(
        os.getenv("OPENROUTER_API_KEY", "").strip()
        or os.getenv("AI_API_KEY", "").strip()
    )
    print("\nAstra AI — status")
    print("Tryb: offline / bez aktywnego modelu")
    print(f"Provider docelowy: {config.provider}")
    print(f"Model: {config.model or 'nie wybrano'}")
    print(f"Klucz API: {'ustawiony' if key_present else 'brak'}")
    print(f"Workspace: {Path('workspace').resolve()}")
    print("Wywołania API: wyłączone — konektor modelu nie jest jeszcze aktywny.")


def main() -> None:
    """Uruchamia offline-first terminal Astra AI."""
    print("=" * 48)
    print("ASTRA AI — tryb przygotowania bez modelu")
    print("Komendy: /help, /status, /tasks, /clear, /exit")
    print("Tryb offline nie wysyła żądań do zewnętrznych API.")
    print("=" * 48)

    engine = AgentEngine()
    while True:
        try:
            task = input("\nTy > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nZamykanie Astra AI.")
            break

        if not task:
            continue
        command = task.lower()

        if command in {"/exit", "/quit"}:
            print("Zamykanie Astra AI.")
            break
        if command == "/help":
            print(
                "\nDostępne komendy:\n"
                "  /help   — wyświetla pomoc\n"
                "  /status — pokazuje stan systemu i konfiguracji modelu\n"
                "  /tasks  — pokazuje ostatnie zapisane zadania\n"
                "  /clear  — czyści historię rozmowy\n"
                "  /exit   — kończy działanie\n"
                "\nZadania wymagające rozumowania modelu będą dostępne po "
                "świadomym skonfigurowaniu płatnego API."
            )
            continue
        if command == "/status":
            _print_status()
            continue
        if command == "/tasks":
            tasks = engine.task_store.list_tasks(limit=10)
            if not tasks:
                print("Brak zapisanych zadań.")
            else:
                for item in tasks:
                    print(f"{item.created_at} | {item.status.upper()} | {item.title}")
            continue
        if command == "/clear":
            engine.agent.history.clear()
            print("Historia rozmowy została wyczyszczona.")
            continue

        try:
            print("\nAstra > Pracuję nad zadaniem...")
            result = engine.run(task)
            print(f"\nPlan:\n{result.plan}")
            print(f"\nOdpowiedź:\n{result.answer}")
            print(f"\nWeryfikacja: {result.verification}")
            print("Status: " + ("SUKCES" if result.success else "NIEPOTWIERDZONE"))
        except ModelNotConfiguredError as exc:
            print(f"\n{exc}")
        except Exception as exc:
            print(f"\nBłąd: {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    main()
