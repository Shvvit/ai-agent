from __future__ import annotations

import json
import os
import secrets
import threading
import time
from pathlib import Path

from sandbox.cleanup import cleanup_expired, cleanup_job
from sandbox.errors import SandboxCapacityError, SandboxIntegrityError


class SandboxManager:
    """Owns bounded, uniquely named per-job workspaces under one local root."""

    def __init__(self, root: str | Path, *, max_jobs: int = 32, ttl_seconds: int = 86_400) -> None:
        if isinstance(max_jobs, bool) or not isinstance(max_jobs, int) or not 1 <= max_jobs <= 1024:
            raise ValueError("max_jobs musi mieścić się w zakresie 1–1024.")
        if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int) or not 60 <= ttl_seconds <= 31_536_000:
            raise ValueError("ttl_seconds musi mieścić się w zakresie 60–31536000.")
        raw_root = Path(root).expanduser()
        raw_root.mkdir(parents=True, exist_ok=True)
        if raw_root.is_symlink():
            raise SandboxIntegrityError("Katalog bazowy sandboxa nie może być dowiązaniem symbolicznym.")
        self.root = raw_root.resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError("Katalog bazowy sandboxa musi być katalogiem.")
        self.max_jobs = max_jobs
        self.ttl_seconds = ttl_seconds
        self._lock = threading.RLock()
        if os.name == "posix":
            self.root.chmod(0o700)

    def _active_ids(self) -> list[str]:
        active = []
        from sandbox.cleanup import _validated_job
        for child in self.root.iterdir():
            if child.is_symlink() or not child.is_dir():
                continue
            try:
                _validated_job(self.root, child.name)
                active.append(child.name)
            except (SandboxIntegrityError, ValueError):
                continue
        return active

    def create_job(self) -> tuple[str, Path]:
        with self._lock:
            self.cleanup_expired()
            if len(self._active_ids()) >= self.max_jobs:
                raise SandboxCapacityError("Osiągnięto limit aktywnych sandboxów.")
            for _ in range(8):
                job_id = secrets.token_hex(16)
                target = self.root / job_id
                try:
                    target.mkdir(mode=0o700)
                except FileExistsError:
                    continue
                metadata = {"job_id": job_id, "created_at": time.time(), "version": 1}
                marker = target / ".astra-sandbox.json"
                try:
                    with marker.open("x", encoding="utf-8") as stream:
                        json.dump(metadata, stream, separators=(",", ":"))
                        stream.flush()
                        os.fsync(stream.fileno())
                    if os.name == "posix":
                        marker.chmod(0o600)
                except Exception:
                    import shutil
                    shutil.rmtree(target, ignore_errors=True)
                    raise
                return job_id, target
            raise RuntimeError("Nie udało się wygenerować unikalnego identyfikatora sandboxa.")

    def get_job_path(self, job_id: str) -> Path:
        from sandbox.cleanup import _validated_job
        with self._lock:
            return _validated_job(self.root, job_id)

    def cleanup_job(self, job_id: str) -> bool:
        with self._lock:
            return cleanup_job(self.root, job_id)

    def cleanup_expired(self, *, now: float | None = None) -> list[str]:
        with self._lock:
            return cleanup_expired(self.root, ttl_seconds=self.ttl_seconds, now=now)
