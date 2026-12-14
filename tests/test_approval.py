from __future__ import annotations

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
    assert not approvals.consume(issued.token, "backup") is False
