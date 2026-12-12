from __future__ import annotations

import argparse
import json
from pathlib import Path

from awe.handoff import build_handoff, render_prompt
from awe.store import Store
from awe.worker import Worker


def main() -> int:
    parser = argparse.ArgumentParser(prog="awe", description="Autonomous Work Engine")
    parser.add_argument("--db", default=".awe/state.sqlite3")
    parser.add_argument("--workspace", default=".")
    sub = parser.add_subparsers(dest="action", required=True)

    add = sub.add_parser("add", help="Dodaj zadanie")
    add.add_argument("--project", required=True)
    add.add_argument("--title", required=True)
    add.add_argument("--command", required=True, help="Polecenie jako tablica JSON")
    add.add_argument("--attempts", type=int, default=3)
    add.add_argument("--timeout", type=int, default=600)

    sub.add_parser("list", help="Pokaż zadania")
    run = sub.add_parser("run", help="Wykonaj ograniczoną liczbę zadań")
    run.add_argument("--max-tasks", type=int, default=10)
    run.add_argument("--watch", action="store_true", help="Pracuj do wyczerpania kolejki lub limitu czasu")
    run.add_argument("--max-runtime", type=int, default=3600)
    run.add_argument("--idle-timeout", type=int, default=300)
    sub.add_parser("resume", help="Wznów po ręcznym sprawdzeniu")
    sub.add_parser("pause", help="Zatrzymaj wykonywanie")
    handoff = sub.add_parser("handoff", help="Zapisz stan i instrukcję dla następnej sesji")
    handoff.add_argument("--output", default="HANDOFF.json")
    handoff.add_argument("--prompt-output", default="NEXT_SESSION.txt")

    args = parser.parse_args()
    store = Store(args.db)

    if args.action == "add":
        command = json.loads(args.command)
        task_id = store.add_task(args.project, args.title, command, args.attempts, args.timeout)
        print(f"Dodano zadanie #{task_id}")
    elif args.action == "list":
        for task in store.list_tasks():
            print(f"#{task['id']} [{task['status']}] {task['project']}: {task['title']} "
                  f"({task['attempts']}/{task['max_attempts']})")
    elif args.action == "run":
        worker = Worker(store, Path(args.workspace))
        count = worker.serve(args.max_runtime, args.idle_timeout, max_tasks=args.max_tasks) if args.watch else worker.run(args.max_tasks)
        print(f"Wykonano zadań: {count}")
    elif args.action == "pause":
        store.set_paused(True)
        print("Silnik zatrzymany.")
    elif args.action == "resume":
        store.set_paused(False)
        print("Silnik wznowiony.")
    elif args.action == "handoff":
        path = build_handoff(store, args.output, args.workspace)
        prompt_path = Path(args.prompt_output)
        prompt_path.parent.mkdir(parents=True, exist_ok=True)
        prompt_path.write_text(render_prompt(path), encoding="utf-8")
        print(f"Stan zapisany: {path}")
        print(f"Instrukcja następnej sesji: {prompt_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
