from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from awe.store import Store


def build_handoff(store: Store, output: str | Path, project_root: str | Path = ".") -> Path:
    """Write a compact, portable handoff for a new AI session."""
    root = Path(project_root).resolve()
    tasks = store.list_tasks()
    payload = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "workspace": str(root),
        "tasks": tasks,
        "next_action": (
            "Read this handoff and repository docs, inspect git status and latest test results, "
            "then continue the oldest queued task. Do not repeat succeeded tasks."
        ),
        "constraints": [
            "Never claim success without a recorded test result.",
            "Use bounded task batches and explicit timeouts.",
            "Do not publish, merge, delete, spend money, or change account settings without approval.",
            "If context is running low, regenerate this handoff before stopping.",
            "A new ChatGPT chat must be opened by the user; this file is the transfer mechanism."
        ],
    }
    destination = Path(output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(destination)
    return destination


def render_prompt(handoff_path: str | Path) -> str:
    path = Path(handoff_path).resolve()
    return (
        "Kontynuujesz istniejący projekt Autonomous Work Engine. "
        "Najpierw przeczytaj plik handoff: " + str(path) + ". "
        "Sprawdź repozytorium, branch, status GitHub Actions i testy. "
        "Nie zaczynaj od nowa, nie powtarzaj ukończonych zadań. "
        "Zapisuj stan po każdym etapie. Nowy czat nie uruchamia się automatycznie; "
        "użytkownik otwiera go i przekazuje tę instrukcję."
    )
