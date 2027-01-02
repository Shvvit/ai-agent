from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class OrderNotificationStore:
    """Durable, local-only deduplication for desktop alerts about newly received orders."""

    def __init__(self, database_path: str | Path) -> None:
        requested_path = Path(database_path).expanduser()
        if requested_path.is_symlink():
            raise ValueError("Ścieżka bazy powiadomień nie może być dowiązaniem symbolicznym.")
        self.path = requested_path.resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        db = self._connect()
        try:
            db.execute(
                """CREATE TABLE IF NOT EXISTS order_notification_state (
                    order_id TEXT PRIMARY KEY,
                    notified_at TEXT NOT NULL
                )"""
            )
            db.execute(
                """CREATE TABLE IF NOT EXISTS order_notification_meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )"""
            )
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA busy_timeout=5000")
            db.execute("BEGIN IMMEDIATE")
            return db
        except Exception:
            db.close()
            raise

    def poll(self, order_store: Any, *, limit: int = 500) -> list[dict[str, Any]]:
        """Deliver new orders once using a durable cursor; batches never skip bursts."""
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("Limit powiadomień musi należeć do zakresu 1–500.")
        if not callable(getattr(order_store, "list_after", None)) or not callable(
            getattr(order_store, "list_recent", None)
        ):
            raise TypeError("Magazyn zamówień musi obsługiwać list_after i list_recent.")
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            db = self._connect()
            try:
                initialized = db.execute(
                    "SELECT 1 FROM order_notification_meta WHERE key='initialized'"
                ).fetchone()
                cursor_version = db.execute(
                    "SELECT value FROM order_notification_meta WHERE key='cursor_version'"
                ).fetchone()
                if initialized is not None and cursor_version is None:
                    # Upgrade databases created by the previous bounded-list implementation.
                    # Existing IDs are history, not fresh notifications.
                    legacy_orders = order_store.list_recent(limit=limit)
                    db.executemany(
                        "INSERT OR IGNORE INTO order_notification_state(order_id,notified_at) VALUES (?,?)",
                        [(str(item["id"]), now) for item in legacy_orders],
                    )
                    if legacy_orders:
                        newest = max(legacy_orders, key=lambda item: (item["created_at"], item["id"]))
                        db.executemany(
                            "INSERT INTO order_notification_meta(key,value) VALUES (?,?) "
                            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                            [("last_created_at", str(newest["created_at"])),
                             ("last_order_id", str(newest["id"]))],
                        )
                    db.execute(
                        "INSERT INTO order_notification_meta(key,value) VALUES ('cursor_version','1')"
                    )
                    db.commit()
                    return []
                if initialized is None:
                    # Seed only the current tail so historical orders do not alert on first start.
                    orders = order_store.list_recent(limit=limit)
                    db.executemany(
                        "INSERT OR IGNORE INTO order_notification_state(order_id,notified_at) VALUES (?,?)",
                        [(str(item["id"]), now) for item in orders],
                    )
                    if orders:
                        newest = max(orders, key=lambda item: (item["created_at"], item["id"]))
                        db.executemany(
                            "INSERT INTO order_notification_meta(key,value) VALUES (?,?)",
                            [("last_created_at", str(newest["created_at"])),
                             ("last_order_id", str(newest["id"]))],
                        )
                    db.execute(
                        "INSERT INTO order_notification_meta(key,value) VALUES ('initialized',?)",
                        (now,),
                    )
                    db.execute(
                        "INSERT INTO order_notification_meta(key,value) VALUES ('cursor_version','1')"
                    )
                    db.commit()
                    return []

                cursor_created = db.execute(
                    "SELECT value FROM order_notification_meta WHERE key='last_created_at'"
                ).fetchone()
                cursor_id = db.execute(
                    "SELECT value FROM order_notification_meta WHERE key='last_order_id'"
                ).fetchone()
                if (cursor_created is None) != (cursor_id is None):
                    raise RuntimeError("Stan kursora powiadomień jest niespójny.")
                created_at = cursor_created["value"] if cursor_created else None
                order_id = cursor_id["value"] if cursor_id else None
                fresh = order_store.list_after(created_at, order_id, limit=limit)
                for item in fresh:
                    identifier = item.get("id")
                    timestamp = item.get("created_at")
                    if not isinstance(identifier, str) or not identifier or not isinstance(timestamp, str) or not timestamp:
                        raise ValueError("Magazyn zamówień zwrócił nieprawidłowy rekord.")
                    db.execute(
                        "INSERT OR IGNORE INTO order_notification_state(order_id,notified_at) VALUES (?,?)",
                        (identifier, now),
                    )
                if fresh:
                    newest = fresh[-1]
                    db.execute(
                        "INSERT INTO order_notification_meta(key,value) VALUES ('last_created_at',?) "
                        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                        (newest["created_at"],),
                    )
                    db.execute(
                        "INSERT INTO order_notification_meta(key,value) VALUES ('last_order_id',?) "
                        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                        (newest["id"],),
                    )
                db.execute(
                    """DELETE FROM order_notification_state
                       WHERE order_id IN (
                           SELECT order_id FROM order_notification_state
                           ORDER BY notified_at DESC LIMIT -1 OFFSET 2000
                       )"""
                )
                db.commit()
                return fresh
            except Exception:
                db.rollback()
                raise
            finally:
                db.close()
