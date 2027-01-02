from __future__ import annotations

from contextlib import closing

import sqlite3

import pytest

from security.execution_gate import ExecutionGate, ExecutionGateError


def test_execution_gate_defaults_to_enabled_and_persists_operator_pause(tmp_path):
    path = tmp_path / "astra.db"
    gate = ExecutionGate(path)
    assert gate.snapshot().enabled is True
    paused = gate.set_enabled(False)
    assert paused.enabled is False
    assert paused.updated_at
    restarted = ExecutionGate(path)
    assert restarted.snapshot().enabled is False
    with pytest.raises(ExecutionGateError) as error:
        restarted.require_enabled()
    assert error.value.code == "execution_paused"


def test_execution_gate_requires_strict_boolean(tmp_path):
    gate = ExecutionGate(tmp_path / "astra.db")
    for value in (0, 1, "false", None):
        with pytest.raises(TypeError):
            gate.set_enabled(value)


def test_execution_gate_can_resume_explicitly(tmp_path):
    gate = ExecutionGate(tmp_path / "astra.db")
    gate.set_enabled(False)
    assert gate.set_enabled(True).enabled is True
    gate.require_enabled()


def test_execution_gate_fails_closed_when_database_schema_is_invalid(tmp_path):
    path = tmp_path / "broken.db"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE execution_gate (singleton TEXT)")
    with pytest.raises(ExecutionGateError) as error:
        ExecutionGate(path)
    assert error.value.code == "gate_unavailable"
    assert "private" not in str(error.value)
