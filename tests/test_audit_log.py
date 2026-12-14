from __future__ import annotations

import sqlite3
import pytest

from security.audit import AuditLog


def test_audit_log_appends_and_verifies(tmp_path):
    audit = AuditLog(tmp_path / "audit.db")
    assert audit.append("task.started", details={"task_id": "abc"}) == 1
    assert audit.append("task.finished", details={"result": "ok"}) == 2
    assert audit.verify() == (True, 2, None)


def test_audit_log_redacts_secrets(tmp_path):
    audit = AuditLog(tmp_path / "audit.db")
    audit.append("model.request", details={"api_key": "do-not-store", "refresh_token": "refresh-secret", "nested": {"password": "hidden"}})
    with sqlite3.connect(audit.path) as db:
        raw = db.execute("SELECT details_json FROM audit_events").fetchone()[0]
    assert "do-not-store" not in raw
    assert "hidden" not in raw
    assert "refresh-secret" not in raw
    assert "[REDACTED]" in raw
    assert audit.verify()[0]


def test_audit_log_detects_tampering(tmp_path):
    audit = AuditLog(tmp_path / "audit.db")
    audit.append("permission.granted", details={"scope": "workspace"})
    with sqlite3.connect(audit.path) as db:
        db.execute("UPDATE audit_events SET action='permission.escalated' WHERE sequence=1")
    valid, checked, reason = audit.verify()
    assert not valid and checked == 0 and reason is not None


def test_audit_log_rejects_non_json_numbers(tmp_path):
    audit = AuditLog(tmp_path / "audit.db")
    with pytest.raises(ValueError):
        audit.append("bad.event", details={"value": float("nan")})
