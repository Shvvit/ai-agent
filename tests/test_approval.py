from __future__ import annotations

import pytest

from security.approval import ApprovalManager


def test_approval_is_bound_to_one_action_and_consumed_once():
    approvals = ApprovalManager()
    issued = approvals.issue("python:script.py")
    assert not approvals.consume(issued.token, "python:other.py")
    assert not approvals.consume(issued.token, "python:script.py")


def test_approval_is_one_use_for_matching_action():
    approvals = ApprovalManager()
    issued = approvals.issue("python:script.py")
    assert approvals.consume(issued.token, "python:script.py")
    assert not approvals.consume(issued.token, "python:script.py")


def test_approval_rejects_malformed_inputs():
    approvals = ApprovalManager()
    issued = approvals.issue("backup")
    assert not approvals.consume(None, "backup")
    assert not approvals.consume(issued.token, None)
    assert approvals.consume(issued.token, "backup")


@pytest.mark.parametrize("value", ["", "  ", "x" * 513, "bad\\naction", "bad\\x00action", None, 42])
def test_issue_rejects_invalid_action(value):
    with pytest.raises(ValueError):
        ApprovalManager().issue(value)


def test_pending_approvals_are_bounded(tmp_path):
    approvals = ApprovalManager(max_pending=2)
    first = approvals.issue("one")
    approvals.issue("two")
    with pytest.raises(RuntimeError, match="Limit oczekujących"):
        approvals.issue("three")
    assert approvals.consume(first.token, "one")


def test_expired_approvals_are_pruned_before_new_issue(monkeypatch):
    import security.approval as approval_module

    now = [100.0]
    monkeypatch.setattr(approval_module.time, "monotonic", lambda: now[0])
    approvals = ApprovalManager(ttl_seconds=1, max_pending=1)
    first = approvals.issue("first")
    now[0] = 102.0
    second = approvals.issue("second")
    assert not approvals.consume(first.token, "first")
    assert approvals.consume(second.token, "second")


def test_approval_configuration_is_bounded():
    with pytest.raises(ValueError):
        ApprovalManager(ttl_seconds=0)
    with pytest.raises(ValueError):
        ApprovalManager(max_pending=0)
    with pytest.raises(ValueError):
        ApprovalManager(max_pending=100_001)
