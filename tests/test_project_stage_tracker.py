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


def test_project_tracker_rejects_complete_without_evidence():
    errors = validate_stage_tracker(_tracker(numbers=range(1, 19), status="COMPLETE"))
    assert len(errors) == 18
    assert all("cannot be COMPLETE without evidence fields" in error for error in errors)


def test_project_tracker_accepts_complete_only_with_full_evidence():
    evidence = """
- Implementacja: pełny zakres działa.
- Integracja: przepływy end-to-end zweryfikowane.
- Testy: unit, integration i E2E PASS.
- Bezpieczeństwo: audyt i testy negatywne PASS.
- Dokumentacja: aktualna i zgodna z kodem.
- CI SHA: 0123456789abcdef0123456789abcdef01234567
- Odbiór: zatwierdzony odbiór właścicielski.
"""
    sections = []
    for number in range(1, 19):
        sections.extend((f"### {number}. Stage {number}", "**Status: COMPLETE**", evidence))
    assert validate_stage_tracker("\n".join(sections), archive_exists=True) == []


def test_project_tracker_rejects_malformed_ci_sha_for_complete_stage():
    evidence = """
- Implementacja: gotowe.
- Integracja: gotowe.
- Testy: PASS.
- Bezpieczeństwo: PASS.
- Dokumentacja: aktualna.
- CI SHA: not-a-commit
- Odbiór: zaakceptowano.
"""
    sections = []
    for number in range(1, 19):
        sections.extend((f"### {number}. Stage {number}", "**Status: COMPLETE**", evidence))
    errors = validate_stage_tracker("\n".join(sections), archive_exists=True)
    assert len(errors) == 18
    assert all("CI SHA" in error for error in errors)
