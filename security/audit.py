from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_GENESIS = "0" * 64
_SENSITIVE_KEYS = {"authorization", "api_key", "token", "password", "secret", "credential"}


def _safe(value: Any, *, key: str = "", depth: int = 0, budget: list[int] | None = None) -> Any:
    if budget is None:
        budget = [0]
    if budget[0] >= 1_000:
        return "[TRUNCATED: item budget]"
    budget[0] += 1
    normalized_key = "".join(character for character in key[:256].lower() if character.isalnum())
    sensitive_markers = ("authorization", "apikey", "token", "password", "secret",
                         "credential", "privatekey", "bearer")
    if any(marker in normalized_key for marker in sensitive_markers):
        return "[REDACTED]"
    if depth > 8:
        return "[TRUNCATED: nesting limit]"
    if value is None or isinstance(value, (int, float, bool)):
        return value
    if isinstance(value, str):
        return value[:2_000]
    if isinstance(value, dict):
        result = {}
        processed = 0
        for key_name, item_value in value.items():
            if processed >= 50 or budget[0] >= 1_000:
                break
            if isinstance(key_name, str):
                key_text = key_name[:120]
            elif key_name is None or isinstance(key_name, (int, float, bool)):
                key_text = str(key_name)[:120]
            else:
                key_text = f"[key:{type(key_name).__name__[:80]}]"
            result[key_text] = _safe(item_value, key=key_text, depth=depth + 1, budget=budget)
            processed += 1
        if len(value) > processed:
            result["_truncated_items"] = len(value) - processed
        return result
    if isinstance(value, (list, tuple)):
        items = []
        for item in value[:100]:
            if budget[0] >= 1_000:
                items.append("[TRUNCATED: item budget]")
                break
            items.append(_safe(item, depth=depth + 1, budget=budget))
        if len(value) > len(items) and budget[0] < 1_000:
            items.append(f"[TRUNCATED: {len(value) - len(items)} more items]")
        return items
    return f"[UNSUPPORTED: {type(value).__name__[:80]}]"


def _canonical(value: dict[str, Any]) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


class AuditLog:
    """Append-only, hash-chained local audit log. Detects edits/deletions; not a remote trust anchor."""

    def __init__(self, path: str | Path = "data/astra.db") -> None:
        requested_path = Path(path).expanduser()
        if requested_path.is_symlink():
            raise ValueError("Ścieżka bazy audytu nie może być dowiązaniem symbolicznym.")
        self.path = requested_path.resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        with self._connection() as db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS audit_events(
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    action TEXT NOT NULL,
                    details_json TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL UNIQUE
                )"""
            )
            # Guard against accidental mutation through ordinary SQL connections.
            # This is tamper-evident hardening, not protection from a local DB owner
            # who can drop triggers or rewrite the database file.
            db.execute(
                """CREATE TRIGGER IF NOT EXISTS audit_events_no_update
                   BEFORE UPDATE ON audit_events
                   BEGIN SELECT RAISE(ABORT, 'audit log is append-only'); END"""
            )
            db.execute(
                """CREATE TRIGGER IF NOT EXISTS audit_events_no_delete
                   BEFORE DELETE ON audit_events
                   BEGIN SELECT RAISE(ABORT, 'audit log is append-only'); END"""
            )

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        try:
            db.execute("PRAGMA busy_timeout=10000")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def append(self, action: str, *, actor: str = "local-user", details: dict[str, Any] | None = None) -> int:
        if not isinstance(action, str) or not action.strip() or len(action) > 160:
            raise ValueError("Akcja audytowa musi mieć 1–160 znaków.")
        if not isinstance(actor, str) or not actor.strip() or len(actor) > 120:
            raise ValueError("Nieprawidłowy aktor audytu.")
        if details is not None and not isinstance(details, dict):
            raise ValueError("Szczegóły audytu muszą być obiektem.")
        clean = _safe(details or {})
        details_json = _canonical(clean)
        if len(details_json.encode("utf-8")) > 65_536:
            raise ValueError("Szczegóły audytu przekraczają limit 64 KiB.")
        created = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connection() as db:
            previous = db.execute("SELECT sequence,event_hash FROM audit_events ORDER BY sequence DESC LIMIT 1").fetchone()
            prev_hash = previous[1] if previous else _GENESIS
            event = {"created_at": created, "actor": actor.strip(), "action": action.strip(),
                     "details": clean, "previous_hash": prev_hash}
            digest = hashlib.sha256(_canonical(event).encode("utf-8")).hexdigest()
            cursor = db.execute(
                """INSERT INTO audit_events(created_at,actor,action,details_json,previous_hash,event_hash)
                   VALUES (?,?,?,?,?,?)""",
                (created, actor.strip(), action.strip(), details_json, prev_hash, digest),
            )
            return int(cursor.lastrowid)

    def verify(self) -> tuple[bool, int, str | None]:
        """Stream the hash chain with constant row memory; return validity and checked count."""
        with self._lock, self._connection() as db:
            sequence_row = db.execute(
                "SELECT seq FROM sqlite_sequence WHERE name='audit_events'"
            ).fetchone()
            recorded_high_watermark = int(sequence_row[0]) if sequence_row else 0
            cursor = db.execute(
                """SELECT sequence,created_at,actor,action,details_json,previous_hash,event_hash
                   FROM audit_events ORDER BY sequence"""
            )
            previous = _GENESIS
            expected_sequence = 1
            checked = 0
            while True:
                row = cursor.fetchone()
                if row is None:
                    break
                sequence, created, actor, action, details_json, prev_hash, stored_hash = row
                if sequence != expected_sequence:
                    return False, checked, f"Brak ciągłości sekwencji przy {sequence}."
                if prev_hash != previous:
                    return False, checked, f"Nieprawidłowy łańcuch przy zdarzeniu {sequence}."
                try:
                    if not isinstance(details_json, str) or len(details_json) > 65_536:
                        return False, checked, f"Zbyt duże lub nieprawidłowe dane zdarzenia {sequence}."
                    details = json.loads(details_json)
                    event = {"created_at": created, "actor": actor, "action": action,
                             "details": details, "previous_hash": prev_hash}
                    calculated = hashlib.sha256(_canonical(event).encode("utf-8")).hexdigest()
                except (TypeError, ValueError, RecursionError):
                    return False, checked, f"Nieprawidłowe dane zdarzenia {sequence}."
                if calculated != stored_hash:
                    return False, checked, f"Uszkodzony hash zdarzenia {sequence}."
                previous = stored_hash
                expected_sequence += 1
                checked += 1

        if recorded_high_watermark != checked:
            return False, checked, "Wykryto usunięcie końcowych zdarzeń audytu."
        return True, checked, None
