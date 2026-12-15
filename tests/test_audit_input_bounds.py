from __future__ import annotations

import pytest

from security.audit import AuditLog, _safe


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


@pytest.mark.parametrize("details", [[], "", "invalid", 0])
def test_audit_rejects_non_object_details_even_when_empty_or_falsey(tmp_path, details):
    audit = AuditLog(tmp_path / "astra.db")
    with pytest.raises(ValueError, match="obiektem"):
        audit.append("test.invalid", details=details)


def test_audit_traversal_counter_never_exceeds_global_limit():
    nested = "leaf"
    for _ in range(8):
        nested = [nested] * 100
    budget = [0]
    _safe({"tree": nested}, budget=budget)
    assert budget[0] <= 1_000


def test_audit_sanitizer_never_calls_arbitrary_string_conversion():
    class HostileValue:
        def __str__(self):
            raise AssertionError("untrusted __str__ must never execute")

    class HostileKey:
        def __str__(self):
            raise AssertionError("untrusted key __str__ must never execute")

    clean = _safe({HostileKey(): HostileValue()})
    assert list(clean) == ["[key:HostileKey]"]
    assert clean["[key:HostileKey]"] == "[UNSUPPORTED: HostileValue]"
