from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

from awe.store import Store

# Deliberately narrow. Extend only after reviewing the security implications.
ALLOWED_EXECUTABLES = {
    "python", "python3", "pytest", "ruff", "mypy", "npm", "npx",
    "node", "cargo", "rustc", "make", "cmake", "ctest", "git",
}


class Worker:
    def __init__(self, store: Store, workspace_root: str | Path):
        self.store = store
        self.workspace_root = Path(workspace_root).resolve()
        self.worker_id = f"worker-{uuid4().hex[:8]}"

    def _validate(self, task: dict[str, Any], command: list[str]) -> Path:
        if not command or not all(isinstance(part, str) for part in command):
            raise ValueError("Polecenie musi być niepustą listą argumentów tekstowych")
        executable = Path(command[0]).name.lower()
        if executable not in ALLOWED_EXECUTABLES:
            raise PermissionError(f"Program '{executable}' nie znajduje się na allowliście")
        project = (self.workspace_root / task["project"]).resolve()
        if project != self.workspace_root and self.workspace_root not in project.parents:
            raise PermissionError("Ścieżka projektu wychodzi poza workspace")
        if not project.is_dir():
            raise FileNotFoundError(f"Nie znaleziono katalogu projektu: {project}")
        return project

    def run_one(self) -> bool:
        task = self.store.claim(self.worker_id)
        if task is None:
            return False
        command = json.loads(task["command_json"])
        print(f"[AWE] Start zadania #{task['id']}: {task['title']}", flush=True)
        try:
            cwd = self._validate(task, command)
            env = {
                "PATH": os.environ.get("PATH", ""),
                "CI": "1",
                "PYTHONUNBUFFERED": "1",
            }
            result = subprocess.run(
                command, cwd=cwd, env=env, shell=False,
                capture_output=True, text=True,
                timeout=task["timeout_seconds"], check=False,
            )
            output = (result.stdout or "") + (("\\n" + result.stderr) if result.stderr else "")
            if result.returncode == 0:
                self.store.finish(task["id"], 0, output)
                print(f"[AWE] Zadanie #{task['id']} zakończone poprawnie.", flush=True)
            else:
                self.store.fail(task, output or f"Command exited with {result.returncode}",
                                result.returncode)
                print(f"[AWE] Zadanie #{task['id']} zakończone błędem (kod {result.returncode}).", flush=True)
        except subprocess.TimeoutExpired as exc:
            self.store.fail(task, f"Timeout po {task['timeout_seconds']} sekundach: {exc}")
            print(f"[AWE] Zadanie #{task['id']} przekroczyło limit czasu.", flush=True)
        except Exception as exc:
            self.store.fail(task, f"{type(exc).__name__}: {exc}")
            print(f"[AWE] Błąd zadania #{task['id']}: {type(exc).__name__}: {exc}", flush=True)
        return True

    def run(self, max_tasks: int = 10) -> int:
        if not 1 <= max_tasks <= 100:
            raise ValueError("max_tasks musi być w zakresie 1..100")
        processed = 0
        while processed < max_tasks and self.run_one():
            processed += 1
        return processed

    def serve(self, max_runtime: int = 3600, idle_timeout: int = 300,
              poll_interval: float = 5.0, max_tasks: int = 100) -> int:
        """Poll a durable queue, but always stop at explicit runtime/idle limits."""
        if not 1 <= max_runtime <= 43200:
            raise ValueError("max_runtime musi być w zakresie 1..43200 sekund")
        if not 1 <= idle_timeout <= 3600:
            raise ValueError("idle_timeout musi być w zakresie 1..3600 sekund")
        if not 0.1 <= poll_interval <= 60:
            raise ValueError("poll_interval musi być w zakresie 0.1..60 sekund")
        if not 1 <= max_tasks <= 10000:
            raise ValueError("max_tasks musi być w zakresie 1..10000")
        started = time.monotonic()
        last_work = started
        processed = 0
        print(f"[AWE] Tryb ograniczony: max_runtime={max_runtime}s, idle_timeout={idle_timeout}s.", flush=True)
        while time.monotonic() - started < max_runtime and processed < max_tasks:
            if self.run_one():
                processed += 1
                last_work = time.monotonic()
                continue
            if time.monotonic() - last_work >= idle_timeout:
                break
            time.sleep(poll_interval)
        print(f"[AWE] Koniec trybu ograniczonego. Wykonane zadania: {processed}.", flush=True)
        return processed

    def serve_forever(self, poll_interval: float = 5.0,
                      heartbeat_interval: float = 60.0) -> None:
        """Run continuously until the host sends a stop signal."""
        if not 0.1 <= poll_interval <= 60:
            raise ValueError("poll_interval musi być w zakresie 0.1..60 sekund")
        if not 5 <= heartbeat_interval <= 3600:
            raise ValueError("heartbeat_interval musi być w zakresie 5..3600 sekund")
        print(f"[AWE] Worker {self.worker_id} działa w trybie ciągłym.", flush=True)
        last_heartbeat = time.monotonic()
        processed = 0
        try:
            while True:
                if self.run_one():
                    processed += 1
                    continue
                now = time.monotonic()
                if now - last_heartbeat >= heartbeat_interval:
                    print(f"[AWE] Nadal działa. Łącznie wykonane zadania: {processed}.", flush=True)
                    last_heartbeat = now
                time.sleep(poll_interval)
        except KeyboardInterrupt:
            print(f"[AWE] Zatrzymano. Wykonane zadania: {processed}.", flush=True)
