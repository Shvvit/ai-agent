from __future__ import annotations

import argparse
import json
from pathlib import Path

from awe.store import Store
from awe.worker import Worker


def main() -> int:
    parser = argparse.ArgumentParser(prog="awe", description="Autonomous Work Engine")
    parser.add_argument("--db", default=".awe/state.sqlite3")
    parser.add_argument("--workspace", default=".")
    sub = parser.add_subparsers(dest="action", required=True)

    add = sub.add_parser("add", help="Dodaj zadanie")
    add.add_argument("--project", required=True, help="Katalog projektu względem workspace")
    add.add_argument("--title", required=True)
    add.add_argument("--command", required=True,
                     help='Argumenty polecenia jako JSON, np. ["python","-m","pytest","-q"]')
    add.add_argument("--attempts", type=int, default=3)
    add.add_argument("--timeout", type=int, default=600)

    sub.add_parser("list", help="Pokaż zadania")
    run = sub.add_parser("run", help="Wykonaj ograniczoną liczbę zadań")
    run.add_argument("--max-tasks", type=int, default=10)
    resume = sub.add_parser("resume", help="Wznów po ręcznym sprawdzeniu")
    pause = sub.add_parser("pause", help="Zatrzymaj wykonywanie")

    args = parser.parse_args()
    store = Store(args.db)

    if args.action == "add":
        command = json.loads(args.command)
        task_id = store.add_task(args.project, args.title, command,
                                 args.attempts, args.timeout)
        print(f"Dodano zadanie #{task_id}")
    elif args.action == "list":
        for task in store.list_tasks():
            print(f"#{task['id']} [{task['status']}] {task['project']}: {task['title']} "
                  f"({task['attempts']}/{task['max_attempts']})")
    elif args.action == "run":
        worker = Worker(store, Path(args.workspace))
        print(f"Wykonano zadań: {worker.run(args.max_tasks)}")
    elif args.action == "pause":
        store.set_paused(True)
        print("Silnik zatrzymany.")
    elif args.action == "resume":
        store.set_paused(False)
        print("Silnik wznowiony.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
