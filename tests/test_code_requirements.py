from __future__ import annotations

import json
from pathlib import Path

from scripts.check_code_requirements import validate_code_requirements, verified_weight


ROOT = Path(__file__).resolve().parents[1]


def _registry():
    return json.loads((ROOT / "docs" / "CODE_REQUIREMENTS.json").read_text(encoding="utf-8"))


def test_code_requirements_registry_is_valid_and_weighted_to_100():
    data = _registry()
    assert validate_code_requirements(data, root=ROOT) == []
    verified, denominator = verified_weight(data)
    assert verified == 41
    assert denominator == 100


def test_code_requirements_rejects_duplicate_or_missing_ids():
    data = _registry()
    data["requirements"][1]["id"] = data["requirements"][0]["id"]
    errors = validate_code_requirements(data, root=ROOT)
    assert any("unique IDs C01 through C36" in error for error in errors)


def test_code_requirements_rejects_weights_that_do_not_sum_to_100():
    data = _registry()
    data["requirements"][0]["weight"] += 1
    errors = validate_code_requirements(data, root=ROOT)
    assert any("sum to 100" in error for error in errors)


def test_verified_requirement_requires_full_sha_and_successful_push_and_pr():
    data = _registry()
    data["evidence_sets"]["ci_6858"]["commit_sha"] = "short"
    data["evidence_sets"]["ci_6858"]["ci_runs"][0]["conclusion"] = "failure"
    errors = validate_code_requirements(data, root=ROOT)
    assert any("full commit SHA" in error for error in errors)
    assert any("conclude success" in error for error in errors)


def test_code_requirements_rejects_missing_test_files_and_traversal():
    data = _registry()
    data["requirements"][0]["tests"] = ["../outside.py"]
    errors = validate_code_requirements(data, root=ROOT)
    assert any("unsafe test path" in error for error in errors)


def test_owner_blocked_requires_explicit_owner_action():
    data = _registry()
    data["requirements"][0]["status"] = "OWNER_BLOCKED"
    errors = validate_code_requirements(data, root=ROOT)
    assert any("concrete owner_action" in error for error in errors)


def test_tooling_blocked_requires_a_concrete_blocker():
    data = _registry()
    data["requirements"][0]["status"] = "BLOCKED_BY_TOOLING"
    errors = validate_code_requirements(data, root=ROOT)
    assert any("concrete tooling_blocker" in error for error in errors)


def test_invalid_status_is_rejected():
    data = _registry()
    data["requirements"][0]["status"] = "DONE"
    errors = validate_code_requirements(data, root=ROOT)
    assert any("invalid status" in error for error in errors)



def test_code_requirements_rejects_malformed_unhashable_status_and_event():
    data = _registry()
    data["requirements"][0]["status"] = ["VERIFIED"]
    data["evidence_sets"]["ci_6858"]["ci_runs"][0]["event"] = ["push"]
    errors = validate_code_requirements(data, root=ROOT)
    assert any("invalid status" in error for error in errors)
    assert any("CI event must be push or pull_request" in error for error in errors)
