from __future__ import annotations

import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_CEILING
from pathlib import Path


_MICRO_PLN = Decimal("1000000")


def _month() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def _micro(value: Decimal) -> int:
    return int((value * _MICRO_PLN).to_integral_value(rounding=ROUND_CEILING))


class BudgetExceededError(RuntimeError):
    pass


class BudgetLedger:
    """Persistent monthly pre-request budget reservations and provider-cost accounting."""

    def __init__(self, path: str | Path = "data/astra.db", *, monthly_limit_pln: str = "30") -> None:
        requested_path = Path(path).expanduser()
        if requested_path.is_symlink():
            raise ValueError("Ścieżka bazy budżetu nie może być dowiązaniem symbolicznym.")
        self.path = requested_path.resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(monthly_limit_pln, bool) or not isinstance(monthly_limit_pln, (str, int, Decimal)):
            raise ValueError("Miesięczny limit musi być tekstem, liczbą całkowitą lub Decimal.")
        if isinstance(monthly_limit_pln, str) and len(monthly_limit_pln) > 64:
            raise ValueError("Miesięczny limit ma zbyt długi zapis.")
        try:
            self.limit = Decimal(monthly_limit_pln)
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise ValueError("Miesięczny limit musi być prawidłową liczbą dziesiętną.") from exc
        if not self.limit.is_finite() or self.limit <= 0 or self.limit > Decimal("1000000000"):
            raise ValueError("Miesięczny limit musi być dodatni i nie może przekraczać 1 000 000 000 PLN.")
        self._lock = threading.RLock()
        with self._connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS model_budget (
                id TEXT PRIMARY KEY, month TEXT NOT NULL, amount_micro_pln INTEGER NOT NULL,
                state TEXT NOT NULL CHECK(state IN ('reserved','settled')),
                created_at TEXT NOT NULL
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_budget_month_state ON model_budget(month,state)")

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

    def reserve(self, maximum_cost_pln: Decimal) -> str:
        if not isinstance(maximum_cost_pln, Decimal) or not maximum_cost_pln.is_finite() or maximum_cost_pln <= 0:
            raise ValueError("Rezerwowana kwota musi być skończoną dodatnią wartością Decimal.")
        if maximum_cost_pln > self.limit:
            raise BudgetExceededError("Rezerwacja przekracza skonfigurowany limit miesięczny.")
        amount = _micro(maximum_cost_pln)
        month = _month()
        with self._lock, self._connection() as db:
            row = db.execute("SELECT COALESCE(SUM(amount_micro_pln),0) FROM model_budget WHERE month=?", (month,)).fetchone()
            if int(row[0]) + amount > _micro(self.limit):
                raise BudgetExceededError("Twardy lokalny limit miesięczny zablokował żądanie przed wysłaniem.")
            identifier = str(uuid.uuid4())
            db.execute("INSERT INTO model_budget VALUES (?,?,?,'reserved',?)",
                       (identifier, month, amount, datetime.now(timezone.utc).isoformat()))
        return identifier

    def settle(self, reservation_id: str, actual_cost_pln: Decimal | None = None) -> None:
        if not isinstance(reservation_id, str) or not reservation_id or len(reservation_id) > 64:
            raise ValueError("Nieprawidłowy identyfikator rezerwacji.")
        if actual_cost_pln is not None and (
            not isinstance(actual_cost_pln, Decimal) or not actual_cost_pln.is_finite()
            or actual_cost_pln < 0 or actual_cost_pln > Decimal("1000000000")
        ):
            raise ValueError(
                "Rzeczywisty koszt musi być skończoną wartością Decimal z zakresu 0–1 000 000 000 PLN."
            )
        with self._lock, self._connection() as db:
            row = db.execute("SELECT amount_micro_pln,state FROM model_budget WHERE id=?", (reservation_id,)).fetchone()
            if row is None:
                raise KeyError("Nieznana rezerwacja budżetu.")
            if row[1] != "reserved":
                raise ValueError("Rezerwacja została już rozliczona.")
            amount = int(row[0]) if actual_cost_pln is None else _micro(actual_cost_pln)
            if amount < 0:
                raise ValueError("Koszt nie może być ujemny.")
            db.execute("UPDATE model_budget SET amount_micro_pln=?,state='settled' WHERE id=?",
                       (amount, reservation_id))

    def status(self) -> dict[str, str]:
        month = _month()
        with self._lock, self._connection() as db:
            row = db.execute("SELECT COALESCE(SUM(amount_micro_pln),0) FROM model_budget WHERE month=?", (month,)).fetchone()
        committed = Decimal(int(row[0])) / _MICRO_PLN
        return {
            "month": month,
            "limit_pln": str(self.limit),
            "committed_pln": str(committed),
            "remaining_pln": str(max(Decimal(0), self.limit - committed)),
            "over_budget_pln": str(max(Decimal(0), committed - self.limit)),
        }
