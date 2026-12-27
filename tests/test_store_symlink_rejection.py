from __future__ import annotations

import pytest

from automation.scheduler import PersistentScheduler
from agents.run_store import AgentRunStore
from api.order_intake import OrderStore
from business.order_notifications import OrderNotificationStore
from business.outreach import OutreachManager
from business.pipeline import BusinessPipeline
from business.projects import ProjectStore
from business.proposals import ProposalManager
from core.event_bus import EventBus
from models.budget import BudgetLedger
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


@pytest.mark.parametrize("store_name", [
    "agent_run_store", "event_bus", "budget_ledger", "order_notifications",
    "outreach", "projects", "proposals", "order_intake", "business_pipeline",
])
def test_remaining_sqlite_entry_points_reject_database_symlinks(tmp_path, store_name):
    target = tmp_path / "real-extra-database.db"
    target.touch()
    link = tmp_path / "linked-extra-database.db"
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available on this platform.")

    factories = {
        "agent_run_store": lambda: AgentRunStore(link),
        "event_bus": lambda: EventBus(journal_path=link),
        "budget_ledger": lambda: BudgetLedger(link),
        "order_notifications": lambda: OrderNotificationStore(link),
        "outreach": lambda: OutreachManager(link, workspace=tmp_path / "outreach-workspace"),
        "projects": lambda: ProjectStore(link, workspace=tmp_path / "projects-workspace"),
        "proposals": lambda: ProposalManager(link, workspace=tmp_path / "proposals-workspace"),
        "order_intake": lambda: OrderStore(link),
        "business_pipeline": lambda: BusinessPipeline(link, workspace=tmp_path / "pipeline-workspace"),
    }
    with pytest.raises(ValueError):
        factories[store_name]()
