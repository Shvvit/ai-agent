from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

from sandbox.errors import SandboxIntegrityError


_MARKER = ".astra-sandbox.json"


def _validated_job(root: Path, job_id: str) -> Path:
    if not isinstance(job_id, str) or not job_id or len(job_id) > 64:
        raise ValueError("Nieprawidłowy identyfikator sandboxa.")
    if any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for char in job_id):
        raise ValueError("Nieprawidłowy identyfikator sandboxa.")
    target = root / job_id
    if target.is_symlink() or not target.is_dir():
        raise SandboxIntegrityError("Katalog zadania nie istnieje lub jest dowiązaniem.")
    resolved = target.resolve(strict=True)
    if resolved.parent != root:
        raise SandboxIntegrityError("Katalog zadania znajduje się poza katalogiem sandboxów.")
    marker = target / _MARKER
    if marker.is_symlink() or not marker.is_file():
        raise SandboxIntegrityError("Brak znacznika własności sandboxa.")
    try:
        metadata = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SandboxIntegrityError("Nie można zweryfikować znacznika sandboxa.") from exc
    if not isinstance(metadata, dict) or metadata.get("job_id") != job_id or not isinstance(metadata.get("created_at"), (int, float)):
        raise SandboxIntegrityError("Znacznik sandboxa jest nieprawidłowy.")
    return target


def cleanup_job(root: str | Path, job_id: str) -> bool:
    """Remove only a direct child with a valid manager-created ownership marker."""
    base = Path(root).expanduser().resolve(strict=True)
    target = _validated_job(base, job_id)
    shutil.rmtree(target)
    return True


def cleanup_expired(root: str | Path, *, ttl_seconds: int, now: float | None = None) -> list[str]:
    if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int) or not 60 <= ttl_seconds <= 31_536_000:
        raise ValueError("ttl_seconds musi mieścić się w zakresie 60–31536000.")
    current = time.time() if now is None else now
    if isinstance(current, bool) or not isinstance(current, (int, float)):
        raise ValueError("Nieprawidłowy czas.")
    base = Path(root).expanduser().resolve(strict=True)
    removed: list[str] = []
    for child in base.iterdir():
        if child.is_symlink() or not child.is_dir():
            continue
        try:
            job = _validated_job(base, child.name)
            metadata = json.loads((job / _MARKER).read_text(encoding="utf-8"))
            if current - float(metadata["created_at"]) >= ttl_seconds:
                shutil.rmtree(job)
                removed.append(child.name)
        except (SandboxIntegrityError, OSError, ValueError, TypeError, KeyError):
            # Unknown or damaged directories are intentionally left untouched.
            continue
    return removed
