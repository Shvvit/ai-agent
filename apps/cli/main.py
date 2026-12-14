from __future__ import annotations

import os
from pathlib import Path

from agents.base import ModelNotConfiguredError
from config.model_config import ModelConfig
from core.engine import AgentEngine
from core.health import collect_health
from core.logging_config import configure_logging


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
    print("Komendy: /help, /status, /health, /tasks, /clear, /exit")
    print("Tryb offline nie wysyła żądań do zewnętrznych API.")
    print("=" * 48)

    logger = configure_logging()
    logger.info("Astra CLI uruchomione w trybie offline")
    engine = AgentEngine()
    while True:
        try:
            task = input("\nTy > ").strip()
        except (EOFError, KeyboardInterrupt):
            logger.info("Astra CLI zamknięte")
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
                "  /health — pokazuje lokalne użycie zasobów\n"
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
        if command == "/health":
            health = collect_health()
            print(
                f"CPU: {health.cpu_percent:.1f}% | "
                f"RAM: {health.memory_percent:.1f}% "
                f"({health.memory_available_bytes // (1024 ** 2)} MiB wolne) | "
                f"Dysk: {health.disk_percent:.1f}% "
                f"({health.disk_free_bytes // (1024 ** 3)} GiB wolne)"
            )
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
            logger.info("Zadanie niedostępne: brak skonfigurowanego modelu")
            print(f"\n{exc}")
        except Exception as exc:
            logger.exception("Błąd wykonania polecenia")
            print(f"\nBłąd: {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    main()
