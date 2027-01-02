from __future__ import annotations

import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping


_MAX_INTEGER = 2**63 - 1
_STATUSES = {"new", "qualified", "proposal", "won", "lost"}
_PRODUCT_STATUS = re.compile(r"[a-z][a-z0-9_]{0,39}")


def _integer(value: Any, label: str, *, signed: bool = False) -> int:
    minimum = -_MAX_INTEGER - 1 if signed else 0
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= _MAX_INTEGER:
        raise ValueError(f"Nieprawidłowa wartość agregatu Analytics: {label}.")
    return value


def _counts(value: Any, allowed: set[str] | None = None) -> dict[str, int]:
    if not isinstance(value, dict) or len(value) > 40:
        raise ValueError("Nieprawidłowa mapa agregatów Analytics.")
    result: dict[str, int] = {}
    for key, amount in value.items():
        if not isinstance(key, str) or not _PRODUCT_STATUS.fullmatch(key):
            raise ValueError("Nieprawidłowy klucz agregatu Analytics.")
        if allowed is not None and key not in allowed:
            raise ValueError("Nieznany status CRM w agregacie Analytics.")
        result[key] = _integer(amount, key)
    return dict(sorted(result.items()))


class AnalyticsHistoryStore:
    """Bounded SQLite history of aggregate-only KPI snapshots; never stores PII."""

    def __init__(self, database_path: str | Path, *, retention: int = 365) -> None:
        if isinstance(retention, bool) or not isinstance(retention, int) or not 1 <= retention <= 3650:
            raise ValueError("Retencja Analytics musi należeć do zakresu 1–3650.")
        requested_path = Path(database_path).expanduser()
        if requested_path.is_symlink():
            raise ValueError("Ścieżka bazy Analytics nie może być dowiązaniem symbolicznym.")
        self.database_path = requested_path.resolve()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.retention = retention
        with self._connect() as db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS analytics_snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    month TEXT NOT NULL,
                    currency TEXT NOT NULL,
                    captured_at TEXT NOT NULL,
                    sales_json TEXT NOT NULL,
                    projects_total INTEGER NOT NULL,
                    products_total INTEGER NOT NULL,
                    products_by_status_json TEXT NOT NULL,
                    income_minor INTEGER NOT NULL,
                    expense_minor INTEGER NOT NULL,
                    balance_minor INTEGER NOT NULL,
                    treasury_net_profit_minor INTEGER NOT NULL,
                    treasury_shares_json TEXT NOT NULL,
                    treasury_already_allocated INTEGER NOT NULL CHECK(treasury_already_allocated IN (0,1))
                )"""
            )
            db.execute("CREATE INDEX IF NOT EXISTS idx_analytics_history ON analytics_snapshots(month,currency,id DESC)")

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.database_path, timeout=10, isolation_level=None)
        try:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA busy_timeout=10000")
            yield db
        finally:
            db.close()

    @staticmethod
    def _normalize(snapshot: Mapping[str, Any]) -> dict[str, Any]:
        if not isinstance(snapshot, Mapping) or snapshot.get("scope") != "local_aggregate_only":
            raise ValueError("Analytics przyjmuje wyłącznie lokalny snapshot agregatów.")
        sales = snapshot.get("sales")
        projects = snapshot.get("projects")
        products = snapshot.get("products")
        finance = snapshot.get("finance")
        treasury = snapshot.get("treasury")
        if not all(isinstance(item, Mapping) for item in (sales, projects, products, finance, treasury)):
            raise ValueError("Snapshot Analytics ma nieprawidłową strukturę.")
        month, currency = treasury.get("month"), treasury.get("currency")
        if not isinstance(month, str) or not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
            raise ValueError("Nieprawidłowy miesiąc snapshotu Analytics.")
        if not isinstance(currency, str) or not re.fullmatch(r"[A-Z]{3}", currency):
            raise ValueError("Nieprawidłowa waluta snapshotu Analytics.")
        if finance.get("currency") != currency:
            raise ValueError("Waluta księgi i podglądu skarbca musi być zgodna.")
        sales_counts = _counts(sales.get("by_status"), _STATUSES)
        sales_value = {
            "total": _integer(sales.get("total"), "sales.total"),
            "by_status": sales_counts,
            "open_estimated_value_minor": _integer(sales.get("open_estimated_value_minor"), "sales.open_estimated_value_minor"),
            "won_estimated_value_minor": _integer(sales.get("won_estimated_value_minor"), "sales.won_estimated_value_minor"),
            "average_record_completeness": sales.get("average_record_completeness"),
        }
        completeness = sales_value["average_record_completeness"]
        if isinstance(completeness, bool) or not isinstance(completeness, (int, float)) or not 0 <= completeness <= 100:
            raise ValueError("Nieprawidłowa kompletność rekordów CRM.")
        if sum(sales_counts.values()) != sales_value["total"]:
            raise ValueError("Liczba statusów CRM nie zgadza się z liczbą leadów.")
        product_counts = _counts(products.get("by_status"))
        if sum(product_counts.values()) != _integer(products.get("total"), "products.total"):
            raise ValueError("Liczba statusów produktów nie zgadza się z liczbą produktów.")
        shares = _counts(treasury.get("shares_minor"))
        allocated = treasury.get("already_allocated")
        income = _integer(finance.get("income_minor"), "finance.income_minor")
        expense = _integer(finance.get("expense_minor"), "finance.expense_minor")
        balance = _integer(finance.get("balance_minor"), "finance.balance_minor", signed=True)
        if income - expense != balance:
            raise ValueError("Saldo księgi nie zgadza się z wpływami i wydatkami.")
        if not isinstance(allocated, bool):
            raise ValueError("Nieprawidłowy stan alokacji skarbca.")
        return {
            "month": month, "currency": currency,
            "sales": sales_value,
            "projects_total": _integer(projects.get("total"), "projects.total"),
            "products_total": _integer(products.get("total"), "products.total"),
            "products_by_status": product_counts,
            "income_minor": income,
            "expense_minor": expense,
            "balance_minor": balance,
            "treasury_net_profit_minor": _integer(treasury.get("net_profit_minor"), "treasury.net_profit_minor", signed=True),
            "treasury_shares": shares,
            "treasury_already_allocated": allocated,
        }

    def record(self, snapshot: Mapping[str, Any]) -> int:
        """Persist only whitelisted aggregate values and prune beyond configured retention."""
        item = self._normalize(snapshot)
        captured_at = datetime.now(timezone.utc).isoformat()
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                cursor = db.execute(
                    """INSERT INTO analytics_snapshots
                    (month,currency,captured_at,sales_json,projects_total,products_total,
                     products_by_status_json,income_minor,expense_minor,balance_minor,
                     treasury_net_profit_minor,treasury_shares_json,treasury_already_allocated)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (item["month"], item["currency"], captured_at,
                     json.dumps(item["sales"], sort_keys=True, separators=(",", ":")),
                     item["projects_total"], item["products_total"],
                     json.dumps(item["products_by_status"], sort_keys=True, separators=(",", ":")),
                     item["income_minor"], item["expense_minor"], item["balance_minor"],
                     item["treasury_net_profit_minor"],
                     json.dumps(item["treasury_shares"], sort_keys=True, separators=(",", ":")),
                     int(item["treasury_already_allocated"])),
                )
                identifier = int(cursor.lastrowid)
                db.execute(
                    """DELETE FROM analytics_snapshots WHERE id NOT IN
                       (SELECT id FROM analytics_snapshots ORDER BY id DESC LIMIT ?)""",
                    (self.retention,),
                )
                db.commit()
                return identifier
            except Exception:
                db.rollback()
                raise

    def trend(self, *, limit: int = 12, currency: str = "PLN") -> list[dict[str, Any]]:
        """Return monthly aggregate KPI points with deltas from the prior captured month."""
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 24:
            raise ValueError("Limit trendu Analytics musi należeć do zakresu 1–24.")
        if not isinstance(currency, str) or not re.fullmatch(r"[A-Z]{3}", currency):
            raise ValueError("Waluta trendu Analytics musi być kodem ASCII, np. PLN.")
        with self._connect() as db:
            rows = db.execute(
                """SELECT current.* FROM analytics_snapshots AS current
                   WHERE current.currency=? AND current.id=(
                       SELECT MAX(previous.id) FROM analytics_snapshots AS previous
                       WHERE previous.month=current.month AND previous.currency=current.currency
                   )
                   ORDER BY current.month DESC LIMIT ?""",
                (currency, limit),
            ).fetchall()
        points: list[dict[str, Any]] = []
        previous: dict[str, int] | None = None
        for row in reversed(rows):
            values = {
                "sales_total": int(json.loads(row["sales_json"])["total"]),
                "projects_total": int(row["projects_total"]),
                "products_total": int(row["products_total"]),
                "balance_minor": int(row["balance_minor"]),
                "treasury_net_profit_minor": int(row["treasury_net_profit_minor"]),
            }
            delta = None if previous is None else {
                key: values[key] - previous[key] for key in values
            }
            points.append({"month": row["month"], "currency": row["currency"], **values, "delta": delta})
            previous = values
        return points

    def list_history(self, *, limit: int = 30, month: str | None = None) -> list[dict[str, Any]]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("Limit historii Analytics musi należeć do zakresu 1–100.")
        if month is not None and (
            not isinstance(month, str) or not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month)
        ):
            raise ValueError("Miesiąc historii Analytics musi mieć format YYYY-MM.")
        query = "SELECT * FROM analytics_snapshots"
        values: tuple[Any, ...] = ()
        if month is not None:
            query += " WHERE month=?"
            values = (month,)
        query += " ORDER BY id DESC LIMIT ?"
        values += (limit,)
        with self._connect() as db:
            rows = db.execute(query, values).fetchall()
        return [{
            "id": row["id"], "month": row["month"], "currency": row["currency"],
            "captured_at": row["captured_at"], "sales": json.loads(row["sales_json"]),
            "projects_total": row["projects_total"], "products_total": row["products_total"],
            "products_by_status": json.loads(row["products_by_status_json"]),
            "income_minor": row["income_minor"], "expense_minor": row["expense_minor"],
            "balance_minor": row["balance_minor"],
            "treasury_net_profit_minor": row["treasury_net_profit_minor"],
            "treasury_shares_minor": json.loads(row["treasury_shares_json"]),
            "treasury_already_allocated": bool(row["treasury_already_allocated"]),
        } for row in rows]
