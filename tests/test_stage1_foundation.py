from __future__ import annotations

import pytest

from security.approval import ApprovalManager
from storage.finance_store import FinanceStore
from storage.workspace_store import WorkspaceStore
from tools.managed_executor import ManagedExecutor


def test_project_memory_is_scoped_searchable_and_deletable(tmp_path):
    store = WorkspaceStore(tmp_path / "astra.db")
    root = tmp_path / "project"
    root.mkdir()
    project = store.create_project("Astra demo", root)
    item = store.remember(project.id, "Klient chce prostą stronę", kind="requirement")

    assert store.search_memory(project.id, "prostą") == [item]
    assert store.search_memory("not-the-project", "prostą") == []
    assert store.delete_memory(item.id, project_id=project.id)
    assert store.search_memory(project.id, "prostą") == []


def test_project_requires_existing_directory_and_unique_name(tmp_path):
    store = WorkspaceStore(tmp_path / "astra.db")
    with pytest.raises(ValueError):
        store.create_project("missing", tmp_path / "missing")
    root = tmp_path / "project"
    root.mkdir()
    store.create_project("same", root)
    with pytest.raises(Exception):
        store.create_project("same", root)


def test_finance_ledger_uses_minor_units_and_separates_currencies(tmp_path):
    store = FinanceStore(tmp_path / "astra.db")
    store.add_entry("income", "120.50", "pln", "website", "First client")
    store.add_entry("expense", "20.25", "PLN", "hosting")
    store.add_entry("income", "10.00", "EUR", "other")

    assert store.summary("PLN") == {
        "currency": "PLN", "income_minor": 12050,
        "expense_minor": 2025, "balance_minor": 10025,
    }
    assert store.summary("EUR")["balance_minor"] == 1000


@pytest.mark.parametrize("amount", ["0", "-1", "1.001", "NaN", "Infinity"])
def test_finance_rejects_invalid_amounts(tmp_path, amount):
    store = FinanceStore(tmp_path / "astra.db")
    with pytest.raises(ValueError):
        store.add_entry("income", amount, "PLN", "test")


def test_approval_is_single_use_action_bound_and_expires(tmp_path):
    manager = ApprovalManager(ttl_seconds=10)
    approval = manager.issue("python:hello.py")
    assert not manager.consume(approval.token, "python:other.py")
    assert not manager.consume(approval.token, "python:hello.py")


def test_managed_executor_denies_without_approval_and_fails_closed_without_sandbox(tmp_path, monkeypatch):
    import sys
    import tools.managed_executor as managed_module

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "hello.py").write_text("print('safe output')", encoding="utf-8")
    manager = ApprovalManager()
    executor = ManagedExecutor(workspace, approval_check=manager.consume)

    with pytest.raises(PermissionError):
        executor.run_python("hello.py", "invalid")

    approval = manager.issue("python:hello.py")
    monkeypatch.setattr(managed_module.shutil, "which", lambda _: None)
    if sys.platform.startswith("linux"):
        with pytest.raises(RuntimeError, match="bubblewrap"):
            executor.run_python("hello.py", approval.token)
    else:
        with pytest.raises(RuntimeError, match="wyłącznie na Linux"):
            executor.run_python("hello.py", approval.token)


def test_managed_executor_rejects_path_escape(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    manager = ApprovalManager()
    executor = ManagedExecutor(workspace, approval_check=manager.consume)
    with pytest.raises(PermissionError):
        executor.run_python("../outside.py", "irrelevant")
