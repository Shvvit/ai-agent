from __future__ import annotations

import pytest

from business.sales import assess_lead, build_sales_overview, rank_leads


def _lead(identifier: str, **overrides):
    record = {
        "id": identifier, "company": "Firma testowa",
        "need": "Potrzebna jest responsywna strona z formularzem rezerwacji.",
        "contact": "kontakt@example.test", "source_url": "https://example.test/oferta",
        "status": "qualified", "estimated_value_minor": 125000,
    }
    record.update(overrides)
    return record


def test_readiness_score_is_transparent_and_not_a_win_probability():
    result = assess_lead(_lead("lead-1"))
    assert result.score == 100
    assert result.missing_fields == ()
    assert "szkic zakresu" in result.next_step
    assert result.estimated_value_minor == 125000


def test_missing_or_invalid_evidence_reduces_readiness():
    result = assess_lead(_lead("lead-2", contact="", source_url="http://example.test", estimated_value_minor=0))
    assert result.score == 45
    assert result.missing_fields == ("adres źródła HTTPS", "kontakt biznesowy (do ręcznej weryfikacji)", "orientacyjna wycena")
    assert result.next_step.startswith("Uzupełnij i ręcznie zweryfikuj")


@pytest.mark.parametrize("estimate", [True, -1, "100"])
def test_invalid_estimated_value_is_rejected(estimate):
    with pytest.raises(ValueError):
        assess_lead(_lead("lead-3", estimated_value_minor=estimate))


def test_rank_is_deterministic_and_lost_leads_are_last():
    leads = [_lead("b", company="Beta", contact=""), _lead("a", company="Alfa"), _lead("c", company="Gamma", status="lost")]
    ranked = rank_leads(leads)
    assert [item.lead_id for item in ranked] == ["a", "b", "c"]
    assert rank_leads(leads, limit=1)[0].lead_id == "a"
    with pytest.raises(ValueError):
        rank_leads(leads, limit=True)


def test_sales_overview_keeps_estimates_separate_by_pipeline_state():
    leads = [
        _lead("new", status="new", estimated_value_minor=10000),
        _lead("qualified", status="qualified", estimated_value_minor=20000),
        _lead("proposal", status="proposal", estimated_value_minor=30000),
        _lead("won", status="won", estimated_value_minor=40000),
        _lead("lost", status="lost", estimated_value_minor=50000),
    ]
    result = build_sales_overview(leads)
    assert result["total"] == 5
    assert result["by_status"] == {"new": 1, "qualified": 1, "proposal": 1, "won": 1, "lost": 1}
    assert result["open_estimated_value_minor"] == 60000
    assert result["won_estimated_value_minor"] == 40000
    assert result["average_record_completeness"] == 100.0


def test_lost_and_won_leads_receive_safe_next_steps():
    assert assess_lead(_lead("lost", status="lost")).next_step.startswith("Nie kontaktuj")
    assert "faktycznym otrzymaniu płatności" in assess_lead(_lead("won", status="won")).next_step



def test_sales_overview_average_includes_every_record_not_only_top_50():
    leads = [_lead(f"lead-{index}") for index in range(60)]
    leads[-1]["contact"] = ""
    result = build_sales_overview(leads)
    assert result["average_record_completeness"] == 99.7


def test_terminal_control_characters_are_removed_from_company_name():
    result = assess_lead(_lead("control", company="Firma\\n\\x1b[31m"))
    assert "\\n" not in result.company
    assert "\\x1b" not in result.company
