from __future__ import annotations

import pytest

from security.audit import AuditLog


def test_audit_rejects_details_over_64_kib(tmp_path):
    audit = AuditLog(tmp_path / "astra.db")
    details = {f"field-{index}": "x" * 2_000 for index in range(40)}
    with pytest.raises(ValueError, match="64 KiB"):
        audit.append("test.large", details=details)
    assert audit.verify() == (True, 0, None)


def test_audit_bounds_nested_container_expansion(tmp_path):
    audit = AuditLog(tmp_path / "astra.db")
    nested = "leaf"
    for _ in range(8):
        nested = [nested] * 100
    audit.append("test.nested", details={"tree": nested})
    valid, count, reason = audit.verify()
    assert (valid, count, reason) == (True, 1, None)


def test_audit_keeps_secret_redaction_with_size_budget(tmp_path):
    audit = AuditLog(tmp_path / "astra.db")
    audit.append("test.redaction", details={"api_key": "do-not-store", "safe": "ok"})
    valid, count, reason = audit.verify()
    assert (valid, count, reason) == (True, 1, None)
