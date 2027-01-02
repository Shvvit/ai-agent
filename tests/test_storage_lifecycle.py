from __future__ import annotations

import sqlite3

import pytest

from automation.scheduler import PersistentScheduler
from api.order_intake import OrderStore
from business.order_notifications import OrderNotificationStore
from business.outreach import OutreachManager
from business.payment_control import PaymentControlStore
from business.pipeline import BusinessPipeline
from business.projects import ProjectStore
from business.proposals import ProposalManager
from business.treasury import TreasuryStore
from business.analytics_history import AnalyticsHistoryStore
from models.budget import BudgetLedger
from security.audit import AuditLog
from security.execution_gate import ExecutionGate
from storage.finance_store import FinanceStore
from storage.workspace_store import WorkspaceStore
from storage.task_store import TaskStore


class _FailingConnection:
    def __init__(self, fail_on: str) -> None:
        self.fail_on = fail_on
        self.closed = False

    def execute(self, statement: str, *_args):
        if statement == self.fail_on:
            raise sqlite3.OperationalError("database is locked")
        return self

    def rollback(self) -> None:
        return None

    def close(self) -> None:
        self.closed = True


@pytest.mark.parametrize(
    ("store_type", "method_name", "path_attribute", "fail_on"),
    [
        (AuditLog, "_connection", "path", "PRAGMA busy_timeout=10000"),
        (OutreachManager, "_connection", "database", "PRAGMA busy_timeout=10000"),
        (TreasuryStore, "_connection", "path", "PRAGMA busy_timeout=10000"),
        (ProposalManager, "_connection", "database", "PRAGMA busy_timeout=10000"),
        (PersistentScheduler, "_connection", "path", "PRAGMA busy_timeout=10000"),
        (FinanceStore, "_connection", "path", "PRAGMA busy_timeout=10000"),
        (PaymentControlStore, "_connection", "path", "PRAGMA busy_timeout=10000"),
        (BusinessPipeline, "_connection", "path", "PRAGMA foreign_keys=ON"),
        (AnalyticsHistoryStore, "_connect", "database_path", "PRAGMA busy_timeout=10000"),
        (WorkspaceStore, "_connection", "path", "PRAGMA foreign_keys=ON"),
        (TaskStore, "_connection", "database_path", "PRAGMA foreign_keys = ON"),
        (OrderNotificationStore, "_connect", "path", "PRAGMA busy_timeout=5000"),
        (ProjectStore, "_connection", "database_path", "PRAGMA busy_timeout=5000"),
        (OrderStore, "_connection", "path", "PRAGMA busy_timeout=5000"),
        (ExecutionGate, "_connection", "database_path", "PRAGMA busy_timeout=2000"),
        (BudgetLedger, "_connection", "path", "PRAGMA busy_timeout=10000"),
    ],
)
def test_sqlite_store_closes_connection_when_setup_fails(
    monkeypatch, tmp_path, store_type, method_name, path_attribute, fail_on
):
    instance = object.__new__(store_type)
    setattr(instance, path_attribute, tmp_path / "store.sqlite3")
    connection = _FailingConnection(fail_on)
    monkeypatch.setattr(sqlite3, "connect", lambda *_args, **_kwargs: connection)

    method = getattr(instance, method_name)
    if method_name == "_connect" and store_type is OrderNotificationStore:
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            method()
    else:
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            with method():
                pass

    assert connection.closed is True
