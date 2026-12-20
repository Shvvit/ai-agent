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


def test_lead_tasks_support_deadlines_status_and_activity_history(tmp_path):
    pipeline = BusinessPipeline(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    lead_id = pipeline.add_lead("Firma D", "Automatyzacja")
    task_id = pipeline.add_lead_task(
        lead_id,
        "Przygotować wycenę",
        "Sprawdzić wymagania i zakres.\nDruga linia.",
        "2027-01-10T12:00:00+01:00",
    )
    task = pipeline.list_lead_tasks(lead_id)[0]
    assert task["id"] == task_id
    assert task["status"] == "open"
    assert task["description"] == "Sprawdzić wymagania i zakres.\nDruga linia."
    assert task["due_at"] == "2027-01-10T11:00:00+00:00"
    assert pipeline.list_lead_tasks(lead_id, status="done") == []

    pipeline.update_lead_task(task_id, "done")
    pipeline.update_lead_task(task_id, "done")
    assert pipeline.list_lead_tasks(lead_id, status="done")[0]["status"] == "done"
    events = pipeline.list_lead_events(lead_id)
    assert [event["event_type"] for event in events][-2:] == ["task.created", "task.updated"]


def test_lead_tasks_reject_invalid_dates_statuses_and_unknown_leads(tmp_path):
    pipeline = BusinessPipeline(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    lead_id = pipeline.add_lead("Firma E", "Strona")
    unknown_id = "00000000-0000-0000-0000-000000000000"
    with pytest.raises(ValueError):
        pipeline.add_lead_task(lead_id, "Zadanie", due_at="2027-01-10T12:00:00")
    with pytest.raises(ValueError):
        pipeline.add_lead_task(lead_id, " " * 201)
    with pytest.raises(KeyError):
        pipeline.update_lead_task(unknown_id, "done")
    with pytest.raises(ValueError):
        pipeline.update_lead_task(unknown_id, "invalid")
    with pytest.raises(ValueError):
        pipeline.update_lead_task(unknown_id, ["done"])
    with pytest.raises(ValueError):
        pipeline.add_lead_task(lead_id, "Zadanie\x00")
    with pytest.raises(ValueError):
        pipeline.list_lead_tasks(lead_id, status=["open"])
    with pytest.raises(ValueError):
        pipeline.add_lead_task("not-a-uuid", "Zadanie")
    with pytest.raises(ValueError):
        pipeline.update_lead_task("not-a-uuid", "done")
    with pytest.raises(ValueError):
        pipeline.list_lead_tasks("not-a-uuid")
    with pytest.raises(KeyError):
        pipeline.add_lead_task(unknown_id, "Zadanie")
    with pytest.raises(ValueError):
        pipeline.list_lead_tasks(lead_id, status="unknown")


@pytest.mark.parametrize("field,value", [
    ("company", "Firma\x1b[31m"),
    ("need", "Potrzeba\x00"),
    ("contact", "kontakt\x7f"),
    ("source", "csv\x1b"),
])
def test_lead_creation_rejects_terminal_and_control_characters(tmp_path, field, value):
    pipeline = BusinessPipeline(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    values = {"company": "Firma", "need": "Strona", "contact": None, "source": "manual"}
    values[field] = value
    with pytest.raises(ValueError, match="znaków sterujących"):
        pipeline.add_lead(**values)


@pytest.mark.parametrize("url", [
    "https://example.test:99999/source",
    "https://[invalid/source",
    "https://user:pass@example.test/source",
    "https://example.test/\x1b[31m",
])
def test_lead_source_url_rejects_malformed_authority_and_controls(tmp_path, url):
    pipeline = BusinessPipeline(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    with pytest.raises(ValueError, match="HTTPS"):
        pipeline.add_lead("Firma", "Strona", source_url=url)


def test_crm_activity_rejects_control_characters_and_invalid_reference_types(tmp_path):
    pipeline = BusinessPipeline(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    lead_id = pipeline.add_lead("Firma", "Strona")
    with pytest.raises(ValueError, match="znaków sterujących"):
        pipeline.record_lead_event(lead_id, "note.created", "Opis\x1b[2J")
    with pytest.raises(ValueError, match="identyfikator"):
        pipeline.record_lead_event(None, "note.created", "Opis")
    with pytest.raises(ValueError, match="identyfikator"):
        pipeline.list_lead_events("bad\x00id")
    with pytest.raises(ValueError, match="identyfikator"):
        pipeline.update_lead(123, "qualified")
