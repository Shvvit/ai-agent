from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "docs" / "CODE_REQUIREMENTS.json"
_ALLOWED = {"NOT_ASSESSED", "IN_PROGRESS", "IMPLEMENTED", "VERIFIED", "BLOCKED_BY_TOOLING", "OWNER_BLOCKED"}
_SHA = re.compile(r"^[0-9a-f]{40}$")
_EXPECTED_IDS = [f"C{index:02d}" for index in range(1, 37)]


def validate_code_requirements(data: Any, *, root: Path = ROOT) -> list[str]:
    """Validate the weighted code requirements and exact-SHA evidence contract."""
    if not isinstance(data, dict):
        return ["registry must be a JSON object"]
    errors: list[str] = []
    schema_version = data.get("schema_version")
    if isinstance(schema_version, bool) or schema_version != 1:
        errors.append("schema_version must equal 1")
    weight_total_declared = data.get("weight_total")
    if isinstance(weight_total_declared, bool) or weight_total_declared != 100:
        errors.append("weight_total must equal 100")
    requirements = data.get("requirements")
    if not isinstance(requirements, list):
        return errors + ["requirements must be a list"]
    evidence_sets = data.get("evidence_sets", {})
    if not isinstance(evidence_sets, dict):
        errors.append("evidence_sets must be an object")
        evidence_sets = {}

    ids = [item.get("id") for item in requirements if isinstance(item, dict)]
    if ids != _EXPECTED_IDS:
        errors.append("requirements must contain unique IDs C01 through C36 in order")

    total_weight = 0
    for item in requirements:
        if not isinstance(item, dict):
            errors.append("each requirement must be an object")
            continue
        requirement_id = item.get("id", "unknown")
        weight = item.get("weight")
        if isinstance(weight, bool) or not isinstance(weight, int) or weight <= 0:
            errors.append(f"{requirement_id}: weight must be a positive integer")
        else:
            total_weight += weight
        for field in ("area", "title"):
            if not isinstance(item.get(field), str) or not item[field].strip():
                errors.append(f"{requirement_id}: {field} must be non-empty text")
        acceptance = item.get("acceptance")
        if not isinstance(acceptance, list) or not acceptance or any(
            not isinstance(value, str) or not value.strip() for value in acceptance
        ):
            errors.append(f"{requirement_id}: acceptance must contain non-empty criteria")
        tests = item.get("tests")
        if not isinstance(tests, list) or not tests or any(
            not isinstance(value, str) or not value.strip() for value in tests
        ):
            errors.append(f"{requirement_id}: tests must contain repository-relative paths")
        else:
            for test_path in tests:
                candidate = Path(test_path)
                if candidate.is_absolute() or ".." in candidate.parts:
                    errors.append(f"{requirement_id}: unsafe test path {test_path!r}")
                elif not (root / candidate).is_file():
                    errors.append(f"{requirement_id}: test file does not exist: {test_path}")

        status = item.get("status")
        if not isinstance(status, str) or status not in _ALLOWED:
            errors.append(f"{requirement_id}: invalid status")
            continue
        if status == "VERIFIED":
            evidence_key = item.get("evidence_set")
            evidence = evidence_sets.get(evidence_key) if isinstance(evidence_key, str) else None
            if not isinstance(evidence, dict):
                errors.append(f"{requirement_id}: VERIFIED requires a known evidence_set")
                continue
            if not isinstance(evidence.get("commit_sha"), str) or not _SHA.fullmatch(evidence["commit_sha"]):
                errors.append(f"{requirement_id}: VERIFIED evidence requires a full commit SHA")
            runs = evidence.get("ci_runs")
            if not isinstance(runs, list) or not runs:
                errors.append(f"{requirement_id}: VERIFIED evidence requires successful CI runs")
                continue
            events: set[str] = set()
            for run in runs:
                if not isinstance(run, dict):
                    errors.append(f"{requirement_id}: CI run evidence must be an object")
                    continue
                run_id = run.get("run_id")
                if isinstance(run_id, bool) or not isinstance(run_id, int) or run_id <= 0:
                    errors.append(f"{requirement_id}: CI run_id must be a positive integer")
                if run.get("conclusion") != "success":
                    errors.append(f"{requirement_id}: every VERIFIED CI run must conclude success")
                event = run.get("event")
                if isinstance(event, str) and event in {"push", "pull_request"}:
                    events.add(event)
                else:
                    errors.append(f"{requirement_id}: CI event must be push or pull_request")
                if not isinstance(run.get("workflow"), str) or not run["workflow"].strip():
                    errors.append(f"{requirement_id}: CI workflow name is required")
            if not {"push", "pull_request"} <= events:
                errors.append(f"{requirement_id}: VERIFIED evidence must include push and pull_request")
        if status == "OWNER_BLOCKED" and (
            not isinstance(item.get("owner_action"), str) or not item["owner_action"].strip()
        ):
            errors.append(f"{requirement_id}: OWNER_BLOCKED requires a concrete owner_action")
        if status == "BLOCKED_BY_TOOLING" and (
            not isinstance(item.get("tooling_blocker"), str) or not item["tooling_blocker"].strip()
        ):
            errors.append(f"{requirement_id}: BLOCKED_BY_TOOLING requires a concrete tooling_blocker")

    if total_weight != 100:
        errors.append(f"requirement weights must sum to 100, got {total_weight}")
    return errors


def verified_weight(data: dict[str, Any]) -> tuple[int, int]:
    requirements = data.get("requirements", [])
    verified = sum(item["weight"] for item in requirements if item.get("status") == "VERIFIED")
    owner_blocked = sum(item["weight"] for item in requirements if item.get("status") == "OWNER_BLOCKED")
    return verified, 100 - owner_blocked


def main() -> int:
    try:
        data = json.loads(REGISTRY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"FAIL: cannot load code requirements registry ({type(exc).__name__})", file=sys.stderr)
        return 1
    errors = validate_code_requirements(data)
    if errors:
        for error in errors:
            print(f"FAIL: {error}", file=sys.stderr)
        return 1
    verified, denominator = verified_weight(data)
    percentage = (verified / denominator * 100) if denominator else 0.0
    implemented = sum(item["weight"] for item in data["requirements"] if item["status"] == "IMPLEMENTED")
    in_progress = sum(item["weight"] for item in data["requirements"] if item["status"] in {"IN_PROGRESS", "NOT_ASSESSED", "BLOCKED_BY_TOOLING"})
    print(f"PASS: {len(data['requirements'])} requirements; weights sum to 100.")
    print(f"Verified code weight: {verified}/{denominator} ({percentage:.1f}%); implemented but unverified: {implemented}; in progress/tooling: {in_progress}.")
    print("This is code-evidence coverage, not production readiness or owner acceptance.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
