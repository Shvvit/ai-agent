from __future__ import annotations

import re
import sqlite3
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping


DEFAULT_SPLIT_BPS = {
    "owner": 6000,
    "reserve": 1500,
    "growth": 1500,
    "operations": 1000,
}
_BUCKETS = ("owner", "reserve", "growth", "operations")
_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


@dataclass(frozen=True)
class ProfitAllocation:
    month: str
    currency: str
    net_profit_minor: int
    shares_minor: Mapping[str, int]
    split_bps: Mapping[str, int]
    created_at: str


class TreasuryStore:
    """Local accounting and profit-allocation planner. Never initiates transfers."""

    def __init__(self, database_path: str | Path = "data/astra.db") -> None:
        requested_path = Path(database_path).expanduser()
        if requested_path.is_symlink():
            raise ValueError("Ścieżka bazy skarbca nie może być dowiązaniem symbolicznym.")
        self.path = requested_path.resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        with self._connection() as db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS treasury_settings (
                    currency TEXT PRIMARY KEY,
                    owner_bps INTEGER NOT NULL,
                    reserve_bps INTEGER NOT NULL,
                    growth_bps INTEGER NOT NULL,
                    operations_bps INTEGER NOT NULL,
                    updated_at TEXT NOT NULL
                )"""
            )
            db.execute(
                """CREATE TABLE IF NOT EXISTS treasury_allocations (
                    month TEXT NOT NULL,
                    currency TEXT NOT NULL,
                    net_profit_minor INTEGER NOT NULL CHECK(net_profit_minor > 0),
                    owner_minor INTEGER NOT NULL CHECK(owner_minor >= 0),
                    reserve_minor INTEGER NOT NULL CHECK(reserve_minor >= 0),
                    growth_minor INTEGER NOT NULL CHECK(growth_minor >= 0),
                    operations_minor INTEGER NOT NULL CHECK(operations_minor >= 0),
                    owner_bps INTEGER NOT NULL,
                    reserve_bps INTEGER NOT NULL,
                    growth_bps INTEGER NOT NULL,
                    operations_bps INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY(month, currency),
                    CHECK(owner_minor + reserve_minor + growth_minor + operations_minor = net_profit_minor)
                )"""
            )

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

    @staticmethod
    def _currency(currency: str) -> str:
        if not isinstance(currency, str) or not re.fullmatch(r"[A-Za-z]{3}", currency):
            raise ValueError("Waluta musi być trzyliterowym kodem, np. PLN.")
        return currency.upper()

    @staticmethod
    def _month(month: str) -> str:
        if not isinstance(month, str) or not _MONTH_RE.fullmatch(month):
            raise ValueError("Miesiąc musi mieć format YYYY-MM.")
        return month

    @staticmethod
    def _validate_split(split: Mapping[str, int]) -> dict[str, int]:
        if not isinstance(split, Mapping) or set(split) != set(_BUCKETS):
            raise ValueError("Podział musi zawierać dokładnie: owner, reserve, growth, operations.")
        values: dict[str, int] = {}
        for key in _BUCKETS:
            value = split[key]
            if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 10000:
                raise ValueError("Udziały muszą być całkowitymi punktami bazowymi od 0 do 10000.")
            values[key] = value
        if sum(values.values()) != 10000:
            raise ValueError("Suma udziałów musi wynosić dokładnie 100%.")
        return values

    def get_split(self, currency: str = "PLN") -> dict[str, int]:
        code = self._currency(currency)
        with self._lock, self._connection() as db:
            row = db.execute("SELECT * FROM treasury_settings WHERE currency=?", (code,)).fetchone()
            if row is None:
                return dict(DEFAULT_SPLIT_BPS)
            return {key: int(row[f"{key}_bps"]) for key in _BUCKETS}

    def set_split(self, split: Mapping[str, int], currency: str = "PLN") -> dict[str, int]:
        code = self._currency(currency)
        values = self._validate_split(split)
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connection() as db:
            db.execute(
                """INSERT INTO treasury_settings
                   (currency,owner_bps,reserve_bps,growth_bps,operations_bps,updated_at)
                   VALUES (?,?,?,?,?,?)
                   ON CONFLICT(currency) DO UPDATE SET
                   owner_bps=excluded.owner_bps,reserve_bps=excluded.reserve_bps,
                   growth_bps=excluded.growth_bps,operations_bps=excluded.operations_bps,
                   updated_at=excluded.updated_at""",
                (code, values["owner"], values["reserve"], values["growth"],
                 values["operations"], now),
            )
        return values

    def _profit_minor(self, db: sqlite3.Connection, month: str, currency: str) -> int:
        start = f"{month}-01T00:00:00"
        year, mon = (int(part) for part in month.split("-"))
        if mon == 12:
            next_month = f"{year + 1:04d}-01-01T00:00:00"
        else:
            next_month = f"{year:04d}-{mon + 1:02d}-01T00:00:00"
        try:
            income = db.execute(
                """SELECT COALESCE(SUM(amount_minor),0) AS total FROM finance_ledger
                   WHERE currency=? AND kind='income' AND occurred_at>=? AND occurred_at<?""",
                (currency, start, next_month),
            ).fetchone()
            expenses = db.execute(
                """SELECT COALESCE(SUM(amount_minor),0) AS total FROM finance_ledger
                   WHERE currency=? AND kind='expense' AND occurred_at>=? AND occurred_at<?""",
                (currency, start, next_month),
            ).fetchone()
        except sqlite3.OperationalError as exc:
            raise ValueError("Księga zawiera sumę poza bezpiecznym zakresem SQLite.") from exc
        return int(income["total"]) - int(expenses["total"])

    @staticmethod
    def _shares(total: int, split: Mapping[str, int]) -> dict[str, int]:
        raw = {key: total * split[key] for key in _BUCKETS}
        shares = {key: raw[key] // 10000 for key in _BUCKETS}
        remainder = total - sum(shares.values())
        order = sorted(_BUCKETS, key=lambda key: (raw[key] % 10000, -_BUCKETS.index(key)), reverse=True)
        for key in order[:remainder]:
            shares[key] += 1
        return shares

    def preview(self, month: str, currency: str = "PLN") -> dict[str, object]:
        period, code = self._month(month), self._currency(currency)
        with self._lock, self._connection() as db:
            net = self._profit_minor(db, period, code)
            row = db.execute(
                "SELECT 1 FROM treasury_allocations WHERE month=? AND currency=?",
                (period, code),
            ).fetchone()
            split_row = db.execute("SELECT * FROM treasury_settings WHERE currency=?", (code,)).fetchone()
        split = (dict(DEFAULT_SPLIT_BPS) if split_row is None else
                 {key: int(split_row[f"{key}_bps"]) for key in _BUCKETS})
        shares = self._shares(max(0, net), split)
        return {
            "month": period, "currency": code, "net_profit_minor": net,
            "shares_minor": shares, "split_bps": split,
            "already_allocated": row is not None,
        }

    def allocate(self, month: str, currency: str = "PLN") -> ProfitAllocation:
        period, code = self._month(month), self._currency(currency)
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connection() as db:
            existing = db.execute(
                "SELECT 1 FROM treasury_allocations WHERE month=? AND currency=?",
                (period, code),
            ).fetchone()
            if existing is not None:
                raise ValueError("Ten miesiąc został już rozliczony. Historia podziału jest niezmienna.")
            net = self._profit_minor(db, period, code)
            if net <= 0:
                raise ValueError("Nie ma dodatniego zysku netto do podziału w tym miesiącu.")
            row = db.execute("SELECT * FROM treasury_settings WHERE currency=?", (code,)).fetchone()
            split = (dict(DEFAULT_SPLIT_BPS) if row is None else
                     {key: int(row[f"{key}_bps"]) for key in _BUCKETS})
            shares = self._shares(net, split)
            db.execute(
                """INSERT INTO treasury_allocations VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (period, code, net, shares["owner"], shares["reserve"], shares["growth"],
                 shares["operations"], split["owner"], split["reserve"], split["growth"],
                 split["operations"], now),
            )
        return ProfitAllocation(period, code, net, shares, split, now)

    def list_allocations(self, limit: int = 24, currency: str = "PLN") -> list[ProfitAllocation]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 120:
            raise ValueError("limit musi mieścić się w zakresie 1–120.")
        code = self._currency(currency)
        with self._lock, self._connection() as db:
            rows = db.execute(
                "SELECT * FROM treasury_allocations WHERE currency=? ORDER BY month DESC LIMIT ?",
                (code, limit),
            ).fetchall()
        return [
            ProfitAllocation(
                row["month"], row["currency"], int(row["net_profit_minor"]),
                {key: int(row[f"{key}_minor"]) for key in _BUCKETS},
                {key: int(row[f"{key}_bps"]) for key in _BUCKETS}, row["created_at"],
            )
            for row in rows
        ]
