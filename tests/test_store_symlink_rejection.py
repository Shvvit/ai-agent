from __future__ import annotations

import pytest

from automation.scheduler import PersistentScheduler
from security.audit import AuditLog
from security.execution_gate import ExecutionGate, ExecutionGateError
from business.analytics_history import AnalyticsHistoryStore
from business.payment_control import PaymentControlStore
from business.treasury import TreasuryStore
from storage.finance_store import FinanceStore
from storage.task_store import TaskStore
from storage.workspace_store import WorkspaceStore


@pytest.mark.parametrize("store_type", [
    PaymentControlStore,
    TreasuryStore,
    AnalyticsHistoryStore,
    PersistentScheduler,
    FinanceStore,
    TaskStore,
    AuditLog,
    WorkspaceStore,
    ExecutionGate,
])
def test_sqlite_store_rejects_database_symlink(tmp_path, store_type):
    target = tmp_path / "real-database.db"
    target.touch()
    link = tmp_path / "linked-database.db"
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available on this platform.")

    if store_type is ExecutionGate:
        with pytest.raises(ExecutionGateError):
            store_type(link)
    else:
        with pytest.raises(ValueError, match="dowiązaniem symbolicznym"):
            store_type(link)
