from __future__ import annotations

import pytest

from automation.scheduler import PersistentScheduler
from business.analytics_history import AnalyticsHistoryStore
from business.payment_control import PaymentControlStore
from business.treasury import TreasuryStore
from storage.finance_store import FinanceStore
from storage.task_store import TaskStore


@pytest.mark.parametrize("store_type", [
    PaymentControlStore,
    TreasuryStore,
    AnalyticsHistoryStore,
    PersistentScheduler,
    FinanceStore,
    TaskStore,
])
def test_sqlite_store_rejects_database_symlink(tmp_path, store_type):
    target = tmp_path / "real-database.db"
    target.touch()
    link = tmp_path / "linked-database.db"
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available on this platform.")

    with pytest.raises(ValueError, match="dowiązaniem symbolicznym"):
        store_type(link)
