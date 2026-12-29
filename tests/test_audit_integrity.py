from __future__ import annotations

from contextlib import closing

import sqlite3

import pytest

from security.audit import AuditLog


def test_audit_log_rejects_ordinary_update_and_delete(tmp_path):
    database = tmp_path / "audit.db"
    audit = AuditLog(database)
    audit.append("task.started", details={"task_id": "one"})

    with closing(sqlite3.connect(database)) as db, db:
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            db.execute("UPDATE audit_events SET action='forged' WHERE sequence=1")
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            db.execute("DELETE FROM audit_events WHERE sequence=1")

    assert audit.verify() == (True, 1, None)


def test_audit_verification_detects_tail_truncation(tmp_path):
    database = tmp_path / "audit.db"
    audit = AuditLog(database)
    audit.append("task.started")
    audit.append("task.completed")

    # Simulate a local database owner bypassing the ordinary SQL guard.
    with closing(sqlite3.connect(database)) as db, db:
        db.execute("DROP TRIGGER audit_events_no_delete")
        db.execute("DELETE FROM audit_events WHERE sequence=2")

    valid, checked, reason = audit.verify()
    assert not valid
    assert checked == 1
    assert "końcowych" in reason


def test_audit_verification_detects_modified_event_after_trigger_bypass(tmp_path):
    database = tmp_path / "audit.db"
    audit = AuditLog(database)
    audit.append("task.started", details={"task_id": "one"})

    with closing(sqlite3.connect(database)) as db, db:
        db.execute("DROP TRIGGER audit_events_no_update")
        db.execute("UPDATE audit_events SET details_json='{}' WHERE sequence=1")

    valid, checked, reason = audit.verify()
    assert not valid
    assert checked == 0
    assert "hash" in reason


def test_audit_verification_streams_large_event_history(tmp_path):
    audit = AuditLog(tmp_path / "audit.db")
    for index in range(1_050):
        audit.append("test.event", details={"index": index})
    assert audit.verify() == (True, 1_050, None)


def test_audit_verification_rejects_oversized_tampered_details_before_json_parse(tmp_path):
    database = tmp_path / "audit.db"
    audit = AuditLog(database)
    audit.append("task.started")

    with closing(sqlite3.connect(database)) as db, db:
        db.execute("DROP TRIGGER audit_events_no_update")
        db.execute("UPDATE audit_events SET details_json=? WHERE sequence=1", (" " * 65_537,))

    valid, checked, reason = audit.verify()
    assert not valid
    assert checked == 0
    assert "Zbyt duże" in reason
