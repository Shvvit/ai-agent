from __future__ import annotations

import pytest

from business.pipeline import BusinessPipeline


def test_lead_activity_timeline_records_creation_updates_and_custom_events(tmp_path):
    pipeline = BusinessPipeline(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    lead_id = pipeline.add_lead("Firma A", "Nowa strona", "kontakt@example.test", source="csv_import")

    events = pipeline.list_lead_events(lead_id)
    assert len(events) == 1
    assert events[0]["event_type"] == "lead.created"
    assert "csv_import" in events[0]["summary"]

    pipeline.update_lead(lead_id, "qualified", "Potwierdzono potrzeby.")
    pipeline.update_lead(lead_id, "qualified", "Potwierdzono potrzeby.")
    pipeline.record_lead_event(lead_id, "proposal.created", "Utworzono szkic oferty.")

    events = pipeline.list_lead_events(lead_id)
    assert [event["event_type"] for event in events] == [
        "lead.created",
        "lead.updated",
        "proposal.created",
    ]
    assert "new → qualified" in events[1]["summary"]
    assert "notatki" in events[1]["summary"]
    assert pipeline.list_lead_events(lead_id, limit=1) == [events[-1]]


def test_lead_activity_rejects_invalid_events_and_limits(tmp_path):
    pipeline = BusinessPipeline(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    lead_id = pipeline.add_lead("Firma B", "Automatyzacja")
    with pytest.raises(ValueError):
        pipeline.record_lead_event(lead_id, "../unsafe", "Opis")
    with pytest.raises(ValueError):
        pipeline.record_lead_event(lead_id, "note", " ")
    with pytest.raises(ValueError):
        pipeline.list_lead_events(lead_id, limit=0)
    with pytest.raises(ValueError):
        pipeline.list_lead_events(lead_id, limit=True)
    with pytest.raises(KeyError):
        pipeline.record_lead_event("missing", "proposal.created", "Oferta")
    with pytest.raises(KeyError):
        pipeline.list_lead_events("missing")


def test_csv_import_records_lead_creation_events(tmp_path):
    csv_file = tmp_path / "leads.csv"
    csv_file.write_text(
        "company,need,contact\nFirma C,Strona WWW,kontakt@example.test\n",
        encoding="utf-8",
    )
    pipeline = BusinessPipeline(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    result = pipeline.import_leads_csv(csv_file)
    assert result["created"] == 1
    lead = pipeline.list_leads()[0]
    events = pipeline.list_lead_events(lead["id"])
    assert [event["event_type"] for event in events] == ["lead.created"]
    assert "csv_import" in events[0]["summary"]
