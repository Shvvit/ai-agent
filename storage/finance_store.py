from __future__ import annotations

import sqlite3
import threading
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal


EntryKind = Literal["income", "expense"]


@dataclass(frozen=True)
class LedgerEntry:
    id: str
    kind: EntryKind
    amount_minor: int
    currency: str
    category: str
    description: str
    occurred_at: str


class FinanceStore:
    """Append-only financial ledger. Records data only; never moves money."""

    def __init__(self, database_path: str | Path = "data/astra.db") -> None:
        self.path = Path(database_path).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        with self._connection() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS finance_ledger (
                id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('income','expense')),
                amount_minor INTEGER NOT NULL CHECK(amount_minor > 0),
                currency TEXT NOT NULL, category TEXT NOT NULL, description TEXT NOT NULL,
                occurred_at TEXT NOT NULL
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_ledger_date ON finance_ledger(occurred_at)")

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level="IMMEDIATE")
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=10000")
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def add_entry(
        self, kind: EntryKind, amount: str | Decimal, currency: str,
        category: str, description: str = "",
    ) -> LedgerEntry:
        if kind not in {"income", "expense"}:
            raise ValueError("Rodzaj wpisu musi być income albo expense.")
        try:
            value = Decimal(str(amount))
        except (InvalidOperation, ValueError) as exc:
            raise ValueError("Kwota musi być prawidłową liczbą dziesiętną.") from exc
        if not value.is_finite() or value <= 0 or value.as_tuple().exponent < -2:
            raise ValueError("Kwota musi być dodatnia i mieć maksymalnie 2 miejsca dziesiętne.")
        if not isinstance(currency, str) or len(currency.strip()) != 3 or not currency.isalpha():
            raise ValueError("Waluta musi być trzyliterowym kodem, np. PLN.")
        if not isinstance(category, str) or not category.strip():
            raise ValueError("Kategoria nie może być pusta.")
        minor = int(value * 100)
        now = datetime.now(timezone.utc).isoformat()
        item = LedgerEntry(str(uuid.uuid4()), kind, minor, currency.upper(),
                           category.strip(), description.strip(), now)
        with self._lock, self._connection() as db:
            db.execute("INSERT INTO finance_ledger VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (item.id, item.kind, item.amount_minor, item.currency,
                        item.category, item.description, item.occurred_at))
        return item

    def summary(self, currency: str = "PLN") -> dict[str, int | str]:
        code = currency.upper()
        with self._lock, self._connection() as db:
            row = db.execute(
                """SELECT
                    COALESCE(SUM(CASE WHEN kind='income' THEN amount_minor ELSE 0 END),0) income,
                    COALESCE(SUM(CASE WHEN kind='expense' THEN amount_minor ELSE 0 END),0) expense
                   FROM finance_ledger WHERE currency=?""", (code,)
            ).fetchone()
        income, expense = int(row["income"]), int(row["expense"])
        return {"currency": code, "income_minor": income, "expense_minor": expense,
                "balance_minor": income - expense}

    def list_entries(self, limit: int = 100) -> list[LedgerEntry]:
        if not 1 <= limit <= 1000:
            raise ValueError("limit musi mieścić się w zakresie 1–1000.")
        with self._lock, self._connection() as db:
            rows = db.execute(
                "SELECT * FROM finance_ledger ORDER BY occurred_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [LedgerEntry(**dict(row)) for row in rows]
