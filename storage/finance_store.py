from __future__ import annotations

import re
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
        requested_path = Path(database_path).expanduser()
        if requested_path.is_symlink():
            raise ValueError("Ścieżka bazy księgi finansowej nie może być dowiązaniem symbolicznym.")
        self.path = requested_path.resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        bootstrap = sqlite3.connect(self.path, timeout=10)
        try:
            bootstrap.execute("PRAGMA journal_mode=WAL")
        finally:
            bootstrap.close()
        with self._connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS finance_ledger (
                id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('income','expense')),
                amount_minor INTEGER NOT NULL CHECK(amount_minor > 0),
                currency TEXT NOT NULL, category TEXT NOT NULL, description TEXT NOT NULL,
                occurred_at TEXT NOT NULL
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_ledger_date ON finance_ledger(occurred_at)")

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA busy_timeout=10000")
            db.execute("BEGIN IMMEDIATE")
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
        if not isinstance(kind, str) or kind not in {"income", "expense"}:
            raise ValueError("Rodzaj wpisu musi być income albo expense.")
        if isinstance(amount, bool) or not isinstance(amount, (str, int, Decimal)):
            raise ValueError("Kwota musi być tekstem, liczbą całkowitą lub Decimal; float jest niedozwolony.")
        try:
            value = Decimal(str(amount))
        except (InvalidOperation, ValueError) as exc:
            raise ValueError("Kwota musi być prawidłową liczbą dziesiętną.") from exc
        if not value.is_finite() or value <= 0 or value.as_tuple().exponent < -2:
            raise ValueError("Kwota musi być dodatnia i mieć maksymalnie 2 miejsca dziesiętne.")
        if not isinstance(currency, str) or not re.fullmatch(r"[A-Za-z]{3}", currency.strip()):
            raise ValueError("Waluta musi być trzyliterowym kodem ASCII, np. PLN.")
        if value > Decimal("92233720368547758"):
            raise ValueError("Kwota przekracza bezpieczny zakres księgi SQLite.")
        if (not isinstance(category, str) or not category.strip() or len(category) > 80
                or any(ord(char) < 32 or ord(char) == 127 for char in category)):
            raise ValueError("Kategoria musi mieć 1–80 znaków bez znaków sterujących.")
        if (not isinstance(description, str) or len(description) > 1000
                or any((ord(char) < 32 and char not in "\n\r\t") or ord(char) == 127 for char in description)):
            raise ValueError("Opis może mieć maksymalnie 1000 znaków bez niedozwolonych znaków sterujących.")
        minor = int(value * 100)
        now = datetime.now(timezone.utc).isoformat()
        item = LedgerEntry(str(uuid.uuid4()), kind, minor, currency.strip().upper(),
                           category.strip(), description.strip(), now)
        with self._lock, self._connection() as db:
            try:
                row = db.execute(
                    "SELECT COALESCE(SUM(amount_minor),0) AS total FROM finance_ledger WHERE currency=? AND kind=?",
                    (item.currency, item.kind),
                ).fetchone()
                existing_total = int(row["total"])
            except sqlite3.OperationalError as exc:
                raise ValueError("Istniejące saldo kategorii przekracza bezpieczny zakres księgi.") from exc
            if existing_total > 9_223_372_036_854_775_807 - item.amount_minor:
                raise ValueError("Suma wpisów dla waluty i rodzaju przekracza bezpieczny zakres SQLite.")
            db.execute("INSERT INTO finance_ledger VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (item.id, item.kind, item.amount_minor, item.currency,
                        item.category, item.description, item.occurred_at))
        return item

    def summary(self, currency: str = "PLN") -> dict[str, int | str]:
        if not isinstance(currency, str) or not re.fullmatch(r"[A-Za-z]{3}", currency.strip()):
            raise ValueError("Waluta musi być trzyliterowym kodem ASCII, np. PLN.")
        code = currency.strip().upper()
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
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("limit musi mieścić się w zakresie 1–1000.")
        with self._lock, self._connection() as db:
            rows = db.execute(
                "SELECT * FROM finance_ledger ORDER BY occurred_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [LedgerEntry(**dict(row)) for row in rows]
