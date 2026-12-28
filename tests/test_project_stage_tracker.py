from __future__ import annotations

from scripts.check_project_stages import validate_stage_tracker


def _tracker(*, numbers=range(1, 19), status="IN PROGRESS"):
    return "\n".join(
        line
        for number in numbers
        for line in (f"### {number}. Stage {number}", f"**Status: {status}**", "")
    )


def test_project_tracker_accepts_exactly_18_full_stages():
    assert validate_stage_tracker(_tracker(), archive_exists=True) == []


def test_project_tracker_rejects_missing_or_out_of_order_stage():
    errors = validate_stage_tracker(_tracker(numbers=list(range(1, 18)) + [19]))
    assert any("1 through 18 in order" in error for error in errors)


def test_project_tracker_rejects_invalid_stage_status():
    errors = validate_stage_tracker(_tracker(status="DONE"))
    assert len(errors) == 18
    assert all("missing or invalid status" in error for error in errors)


def test_project_tracker_requires_legacy_archive():
    errors = validate_stage_tracker(_tracker(), archive_exists=False)
    assert "legacy 54-substep archive is missing" in errors


def test_project_tracker_rejects_retired_numbered_substage_checklists():
    errors = validate_stage_tracker(_tracker() + "\n1. [x] old substage")
    assert any("retired numbered substage" in error for error in errors)


def test_project_tracker_rejects_non_text_input():
    assert validate_stage_tracker(None) == ["tracker content must be text"]
