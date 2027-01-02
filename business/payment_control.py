from __future__ import annotations

import hmac
import json
import os
import re
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any


_CURRENCY = re.compile(r"^[A-Z]{3}$")
_TEXT = re.compile(r"^[^\x00-\x1f]{1,160}$")


class PaymentControlError(ValueError):
    """Invalid or unsafe money-control operation."""


class PaymentControlStore:
    """Provider-neutral payment ledger and payout queue.

    This module never connects to a bank, creates checkout links, or transfers funds.
    It accepts only normalized events after an upstream provider adapter verifies them.
    """

    def __init__(self, database_path: str | Path = "data/astra.db") -> None:
        requested_path = Path(database_path).expanduser()
        if requested_path.is_symlink():
            raise PaymentControlError("Ścieżka bazy płatności nie może być dowiązaniem symbolicznym.")
        self.path = requested_path.resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        with self._connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS finance_ledger (
                id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('income','expense')),
                amount_minor INTEGER NOT NULL CHECK(amount_minor > 0),
                currency TEXT NOT NULL, category TEXT NOT NULL, description TEXT NOT NULL,
                occurred_at TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS payment_events (
                provider_event_id TEXT PRIMARY KEY,
                provider_payment_id TEXT NOT NULL UNIQUE,
                order_id TEXT NOT NULL,
                amount_minor INTEGER NOT NULL CHECK(amount_minor > 0),
                currency TEXT NOT NULL,
                received_at TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS treasury_payout_requests (
                id TEXT PRIMARY KEY,
                amount_minor INTEGER NOT NULL CHECK(amount_minor > 0),
                currency TEXT NOT NULL,
                destination_label TEXT NOT NULL,
                purpose TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN (
                    'pending_guardian_review','approved_manual_only','paid'
                )),
                approved_by TEXT,
                external_reference TEXT UNIQUE,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS treasury_recurring_costs (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                amount_minor INTEGER NOT NULL CHECK(amount_minor > 0),
                currency TEXT NOT NULL,
                due_day INTEGER NOT NULL CHECK(due_day BETWEEN 1 AND 28),
                active INTEGER NOT NULL CHECK(active IN (0,1)),
                created_at TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS treasury_recurring_runs (
                schedule_id TEXT NOT NULL REFERENCES treasury_recurring_costs(id),
                period TEXT NOT NULL,
                payout_id TEXT NOT NULL UNIQUE REFERENCES treasury_payout_requests(id),
                created_at TEXT NOT NULL,
                PRIMARY KEY(schedule_id, period)
            )""")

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
    def _money(amount_minor: int, currency: str) -> tuple[int, str]:
        if isinstance(amount_minor, bool) or not isinstance(amount_minor, int) or amount_minor <= 0:
            raise PaymentControlError("Kwota musi być dodatnią liczbą całkowitą groszy.")
        if not isinstance(currency, str) or not _CURRENCY.fullmatch(currency.upper()):
            raise PaymentControlError("Waluta musi być trzyliterowym kodem, np. PLN.")
        return amount_minor, currency.upper()

    @staticmethod
    def _text(value: str, label: str) -> str:
        if not isinstance(value, str) or not _TEXT.fullmatch(value.strip()):
            raise PaymentControlError(f"Nieprawidłowe pole: {label}.")
        return value.strip()

    def record_signed_payment_event(
        self,
        *,
        event: dict[str, Any],
        provider_event_id: str,
        provider_payment_id: str,
        order_id: str,
        amount_minor: int,
        currency: str,
        signature_verified: bool,
    ) -> dict[str, Any]:
        """Record one settled payment after an adapter has verified provider signature."""
        if signature_verified is not True:
            raise PaymentControlError("Niezweryfikowane zdarzenie płatności.")
        if not isinstance(event, dict) or event.get("type") != "payment.succeeded":
            raise PaymentControlError("Do księgowania dopuszczone jest tylko payment.succeeded.")
        event_id = self._text(provider_event_id, "provider_event_id")
        payment_id = self._text(provider_payment_id, "provider_payment_id")
        order = self._text(order_id, "order_id")
        amount, code = self._money(amount_minor, currency)
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connection() as db:
            existing = db.execute(
                """SELECT provider_payment_id,order_id,amount_minor,currency
                   FROM payment_events WHERE provider_event_id=?""",
                (event_id,),
            ).fetchone()
            if existing:
                if (existing["provider_payment_id"] != payment_id
                        or existing["order_id"] != order
                        or int(existing["amount_minor"]) != amount
                        or existing["currency"] != code):
                    raise PaymentControlError("Identyfikator zdarzenia jest już powiązany z inną płatnością.")
                return {"recorded": False, "duplicate": True, "reason": "event"}
            existing_payment = db.execute(
                """SELECT provider_event_id,order_id,amount_minor,currency
                   FROM payment_events WHERE provider_payment_id=?""",
                (payment_id,),
            ).fetchone()
            if existing_payment:
                if (existing_payment["order_id"] != order
                        or int(existing_payment["amount_minor"]) != amount
                        or existing_payment["currency"] != code):
                    raise PaymentControlError("Identyfikator płatności jest już powiązany z innymi danymi.")
                return {"recorded": False, "duplicate": True, "reason": "payment"}
            db.execute(
                """INSERT INTO payment_events
                   (provider_event_id,provider_payment_id,order_id,amount_minor,currency,received_at)
                   VALUES (?,?,?,?,?,?)""",
                (event_id, payment_id, order, amount, code, now),
            )
            db.execute(
                """INSERT INTO finance_ledger
                   (id,kind,amount_minor,currency,category,description,occurred_at)
                   VALUES (?,'income',?,?,?, ?,?)""",
                (str(uuid.uuid4()), amount, code, "verified_customer_payment",
                 f"Provider payment {payment_id} for order {order}", now),
            )
        return {"recorded": True, "duplicate": False, "amount_minor": amount, "currency": code}

    def balance(self, currency: str = "PLN") -> dict[str, int | str]:
        code = currency.upper()
        if not _CURRENCY.fullmatch(code):
            raise PaymentControlError("Nieprawidłowa waluta.")
        with self._lock, self._connection() as db:
            row = db.execute(
                """SELECT
                   COALESCE(SUM(CASE WHEN kind='income' THEN amount_minor ELSE 0 END),0) income,
                   COALESCE(SUM(CASE WHEN kind='expense' THEN amount_minor ELSE 0 END),0) expense
                   FROM finance_ledger WHERE currency=?""", (code,)
            ).fetchone()
            reserved = db.execute(
                """SELECT COALESCE(SUM(amount_minor),0) amount
                   FROM treasury_payout_requests
                   WHERE currency=? AND status IN ('pending_guardian_review','approved_manual_only')""",
                (code,),
            ).fetchone()["amount"]
        income, expense = int(row["income"]), int(row["expense"])
        return {
            "currency": code,
            "income_minor": income,
            "expense_minor": expense,
            "ledger_balance_minor": income - expense,
            "reserved_minor": int(reserved),
            "available_minor": income - expense - int(reserved),
        }

    def request_payout(
        self, amount_minor: int, currency: str, destination_label: str, purpose: str
    ) -> dict[str, Any]:
        amount, code = self._money(amount_minor, currency)
        destination = self._text(destination_label, "destination_label")
        reason = self._text(purpose, "purpose")
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connection() as db:
            row = db.execute(
                """SELECT
                   COALESCE((SELECT SUM(CASE WHEN kind='income' THEN amount_minor ELSE -amount_minor END)
                             FROM finance_ledger WHERE currency=?),0)
                   - COALESCE((SELECT SUM(amount_minor) FROM treasury_payout_requests
                               WHERE currency=? AND status IN ('pending_guardian_review','approved_manual_only')),0)
                   AS available""", (code, code)
            ).fetchone()
            if amount > int(row["available"]):
                raise PaymentControlError("Brak wystarczających dostępnych środków.")
            payout_id = str(uuid.uuid4())
            db.execute(
                """INSERT INTO treasury_payout_requests
                   (id,amount_minor,currency,destination_label,purpose,status,created_at,updated_at)
                   VALUES (?,?,?,?,?,'pending_guardian_review',?,?)""",
                (payout_id, amount, code, destination, reason, now, now),
            )
        return self.get_payout(payout_id)

    def get_payout(self, payout_id: str) -> dict[str, Any]:
        with self._lock, self._connection() as db:
            row = db.execute(
                "SELECT * FROM treasury_payout_requests WHERE id=?", (str(payout_id),)
            ).fetchone()
        if row is None:
            raise PaymentControlError("Nie znaleziono dyspozycji.")
        return dict(row)

    def list_payouts(self, limit: int = 100) -> list[dict[str, Any]]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise PaymentControlError("limit musi mieścić się w zakresie 1–500.")
        with self._lock, self._connection() as db:
            rows = db.execute(
                "SELECT * FROM treasury_payout_requests ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(row) for row in rows]

    def approve_payout_for_manual_execution(
        self, payout_id: str, approved_by: str, approval_token: str
    ) -> dict[str, Any]:
        approver = self._text(approved_by, "approved_by")
        configured_token = os.environ.get("ASTRA_GUARDIAN_APPROVAL_TOKEN", "")
        if len(configured_token) < 32 or not isinstance(approval_token, str) or not hmac.compare_digest(
            configured_token, approval_token
        ):
            raise PaymentControlError("Brak prawidłowego zatwierdzenia opiekuna.")
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connection() as db:
            cursor = db.execute(
                """UPDATE treasury_payout_requests
                   SET status='approved_manual_only',approved_by=?,updated_at=?
                   WHERE id=? AND status='pending_guardian_review'""",
                (approver, now, str(payout_id)),
            )
            if cursor.rowcount != 1:
                raise PaymentControlError("Dyspozycja nie istnieje lub nie oczekuje na zatwierdzenie.")
        return self.get_payout(payout_id)

    def reconcile_manual_payout(self, payout_id: str, external_reference: str) -> dict[str, Any]:
        """Record a transfer already made outside Astra; this method does not send it."""
        reference = self._text(external_reference, "external_reference")
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connection() as db:
            row = db.execute(
                """SELECT amount_minor,currency,purpose,status
                   FROM treasury_payout_requests WHERE id=?""", (str(payout_id),)
            ).fetchone()
            if row is None or row["status"] != "approved_manual_only":
                raise PaymentControlError("Można rozliczyć wyłącznie zatwierdzoną dyspozycję.")
            db.execute(
                """INSERT INTO finance_ledger
                   (id,kind,amount_minor,currency,category,description,occurred_at)
                   VALUES (?,'expense',?,?,?, ?,?)""",
                (str(uuid.uuid4()), int(row["amount_minor"]), row["currency"],
                 "manual_payout_reconciliation", f"{row['purpose']} · {reference}", now),
            )
            db.execute(
                """UPDATE treasury_payout_requests SET status='paid',external_reference=?,updated_at=?
                   WHERE id=? AND status='approved_manual_only'""",
                (reference, now, str(payout_id)),
            )
        return self.get_payout(payout_id)

    def add_recurring_cost(
        self, name: str, amount_minor: int, currency: str, due_day: int
    ) -> dict[str, Any]:
        label = self._text(name, "name")
        amount, code = self._money(amount_minor, currency)
        if isinstance(due_day, bool) or not isinstance(due_day, int) or not 1 <= due_day <= 28:
            raise PaymentControlError("Dzień płatności musi mieścić się w zakresie 1–28.")
        schedule_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        with self._lock, self._connection() as db:
            db.execute(
                """INSERT INTO treasury_recurring_costs
                   (id,name,amount_minor,currency,due_day,active,created_at)
                   VALUES (?,?,?,?,?,1,?)""",
                (schedule_id, label, amount, code, due_day, now),
            )
            row = db.execute("SELECT * FROM treasury_recurring_costs WHERE id=?", (schedule_id,)).fetchone()
        return dict(row)

    def queue_due_recurring_costs(self, on_date: date | None = None) -> list[dict[str, Any]]:
        """Queue monthly bills for human/guardian review; never pays them automatically."""
        current = on_date or date.today()
        period = current.strftime("%Y-%m")
        now = datetime.now(timezone.utc).isoformat()
        created: list[str] = []
        with self._lock, self._connection() as db:
            schedules = db.execute(
                """SELECT * FROM treasury_recurring_costs
                   WHERE active=1 AND due_day<=? ORDER BY created_at,id""",
                (current.day,),
            ).fetchall()
            for item in schedules:
                existing = db.execute(
                    "SELECT payout_id FROM treasury_recurring_runs WHERE schedule_id=? AND period=?",
                    (item["id"], period),
                ).fetchone()
                if existing:
                    continue
                available = db.execute(
                    """SELECT
                       COALESCE((SELECT SUM(CASE WHEN kind='income' THEN amount_minor ELSE -amount_minor END)
                                 FROM finance_ledger WHERE currency=?),0)
                       - COALESCE((SELECT SUM(amount_minor) FROM treasury_payout_requests
                                   WHERE currency=? AND status IN ('pending_guardian_review','approved_manual_only')),0)
                       AS amount""", (item["currency"], item["currency"])
                ).fetchone()["amount"]
                if int(available) < int(item["amount_minor"]):
                    continue
                payout_id = str(uuid.uuid4())
                db.execute(
                    """INSERT INTO treasury_payout_requests
                       (id,amount_minor,currency,destination_label,purpose,status,created_at,updated_at)
                       VALUES (?,?,?,?,?,'pending_guardian_review',?,?)""",
                    (payout_id, int(item["amount_minor"]), item["currency"],
                     "Project provider account (configure separately)", item["name"], now, now),
                )
                db.execute(
                    "INSERT INTO treasury_recurring_runs VALUES (?,?,?,?)",
                    (item["id"], period, payout_id, now),
                )
                created.append(payout_id)
        return [self.get_payout(item) for item in created]
