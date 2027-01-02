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
        """Return each new order once. First poll seeds history without alerting old orders."""
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("Limit powiadomień musi należeć do zakresu 1–500.")
        orders = order_store.list_recent(limit=limit)
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            db = self._connect()
            try:
                initialized = db.execute(
                    "SELECT 1 FROM order_notification_meta WHERE key='initialized'"
                ).fetchone()
                if initialized is None:
                    db.executemany(
                        "INSERT OR IGNORE INTO order_notification_state(order_id,notified_at) VALUES (?,?)",
                        [(str(item["id"]), now) for item in orders],
                    )
                    db.execute(
                        "INSERT INTO order_notification_meta(key,value) VALUES ('initialized',?)",
                        (now,),
                    )
                    db.commit()
                    return []

                fresh: list[dict[str, Any]] = []
                for item in reversed(orders):
                    cursor = db.execute(
                        "INSERT OR IGNORE INTO order_notification_state(order_id,notified_at) VALUES (?,?)",
                        (str(item["id"]), now),
                    )
                    if cursor.rowcount == 1:
                        fresh.append(dict(item))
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
