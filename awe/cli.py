from __future__ import annotations

import argparse
import json
import platform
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
    run = sub.add_parser("run", help="Wykonaj zadania")
    run.add_argument("--max-tasks", type=int, default=10)
    run.add_argument("--watch", action="store_true", help="Pracuj do wyczerpania kolejki lub limitu czasu")
    run.add_argument("--forever", action="store_true", help="Pracuj stale, aż host zatrzyma proces")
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
        print(f"Dodano zadanie #{task_id}", flush=True)
    elif args.action == "list":
        for task in store.list_tasks():
            print(f"#{task['id']} [{task['status']}] {task['project']}: {task['title']} "
                  f"({task['attempts']}/{task['max_attempts']})")
    elif args.action == "run":
        if args.forever and not args.watch:
            parser.error("--forever wymaga --watch")
        worker = Worker(store, Path(args.workspace))
        print(f"[AWE] Start. Python={platform.python_version()}, workspace={Path(args.workspace).resolve()}, "
              f"database={Path(args.db).resolve()}, kolejka={len(store.list_tasks())} zadań.", flush=True)
        if args.forever:
            worker.serve_forever()
            count = 0
        else:
            count = worker.serve(args.max_runtime, args.idle_timeout, max_tasks=args.max_tasks) if args.watch else worker.run(args.max_tasks)
        print(f"Wykonano zadań: {count}", flush=True)
    elif args.action == "pause":
        store.set_paused(True)
        print("Silnik zatrzymany.", flush=True)
    elif args.action == "resume":
        store.set_paused(False)
        print("Silnik wznowiony.", flush=True)
    elif args.action == "handoff":
        path = build_handoff(store, args.output, args.workspace)
        prompt_path = Path(args.prompt_output)
        prompt_path.parent.mkdir(parents=True, exist_ok=True)
        prompt_path.write_text(render_prompt(path), encoding="utf-8")
        print(f"Stan zapisany: {path}", flush=True)
        print(f"Instrukcja następnej sesji: {prompt_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
