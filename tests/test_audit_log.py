from __future__ import annotations

from contextlib import closing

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
    with closing(sqlite3.connect(audit.path)) as db, db:
        raw = db.execute("SELECT details_json FROM audit_events").fetchone()[0]
    assert "do-not-store" not in raw
    assert "hidden" not in raw
    assert "refresh-secret" not in raw
    assert "[REDACTED]" in raw
    assert audit.verify()[0]


def test_audit_log_detects_tampering(tmp_path):
    audit = AuditLog(tmp_path / "audit.db")
    audit.append("permission.granted", details={"scope": "workspace"})
    # Simulate a local administrator who can alter the DB file and remove
    # the accidental-mutation guard. The hash chain must still detect edits.
    with closing(sqlite3.connect(audit.path)) as db, db:
        db.execute("DROP TRIGGER audit_events_no_update")
        db.execute("UPDATE audit_events SET action='permission.escalated' WHERE sequence=1")
    valid, checked, reason = audit.verify()
    assert not valid and checked == 0 and reason is not None


def test_audit_log_rejects_non_json_numbers(tmp_path):
    audit = AuditLog(tmp_path / "audit.db")
    with pytest.raises(ValueError):
        audit.append("bad.event", details={"value": float("nan")})


def test_audit_log_detects_deletion_of_final_event(tmp_path):
    audit = AuditLog(tmp_path / "audit.db")
    audit.append("task.started", details={"task_id": "one"})
    audit.append("task.completed", details={"task_id": "one"})
    with closing(sqlite3.connect(audit.path)) as db, db:
        db.execute("DROP TRIGGER audit_events_no_delete")
        db.execute("DELETE FROM audit_events WHERE sequence=2")
    valid, checked, reason = audit.verify()
    assert not valid
    assert checked == 1
    assert "usunięcie" in reason.lower()



def test_audit_log_redacts_common_key_variants_and_bounds_payload(tmp_path):
    audit = AuditLog(tmp_path / "audit.db")
    audit.append(
        "credentials.checked",
        details={
            "apiKey": "api-secret",
            "clientSecret": "client-secret",
            "private-key": "private-secret",
            "description": "x" * 2500,
            "items": list(range(150)),
        },
    )
    with closing(sqlite3.connect(audit.path)) as db, db:
        raw = db.execute("SELECT details_json FROM audit_events").fetchone()[0]
    assert "api-secret" not in raw
    assert "client-secret" not in raw
    assert "private-secret" not in raw
    assert "x" * 2500 not in raw
    assert audit.verify()[0]
