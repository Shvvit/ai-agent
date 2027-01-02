from __future__ import annotations

from contextlib import closing

import pytest

from business.outreach import OutreachManager
from business.pipeline import BusinessPipeline


def test_outreach_draft_is_saved_and_never_sent(tmp_path):
    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    lead_id = business.add_lead("Example Ltd", "Website is outdated", contact="public@example.com",
                                source="business directory", source_url="https://example.com")
    manager = OutreachManager(tmp_path / "astra.db", workspace=workspace)
    relative, body = manager.create_draft(lead_id, "Przygotowanie nowej, responsywnej strony.")
    assert (workspace / relative).is_file()
    assert "Example Ltd" in body
    assert "Przygotowanie nowej" in body
    assert "nie będę ponawiać" in body
    assert manager.list_drafts(lead_id)[0]["status"] == "draft"
    assert manager.list_drafts(lead_id)[0]["channel"] == "email"


def test_outreach_requires_existing_lead_and_bounded_offer(tmp_path):
    workspace = tmp_path / "workspace"
    BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    manager = OutreachManager(tmp_path / "astra.db", workspace=workspace)
    with pytest.raises(KeyError):
        manager.create_draft("12345678-1234-4234-8234-123456789abc", "Offer")
    lead_id = BusinessPipeline(tmp_path / "astra.db", workspace=workspace).add_lead("Acme", "Need")
    with pytest.raises(ValueError):
        manager.create_draft(lead_id, "x" * 2001)
    with pytest.raises(ValueError):
        manager.create_draft(lead_id, "Offer", channel="sms")



def test_lead_source_is_persisted_and_http_source_is_rejected(tmp_path):
    business = BusinessPipeline(tmp_path / "astra.db", workspace=tmp_path / "workspace")
    lead_id = business.add_lead(
        "Local business", "Needs a booking page", source="public directory",
        source_url="https://example.com/business",
    )
    lead = business.list_leads()[0]
    assert lead["id"] == lead_id
    assert lead["source"] == "public directory"
    assert lead["source_url"] == "https://example.com/business"
    with pytest.raises(ValueError):
        business.add_lead("Bad source", "Need", source_url="http://example.com")



def test_business_pipeline_migrates_legacy_leads_with_source_fields(tmp_path):
    import sqlite3
    path = tmp_path / "legacy-astra.db"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE leads (
            id TEXT PRIMARY KEY, company TEXT NOT NULL, contact TEXT, need TEXT NOT NULL,
            status TEXT NOT NULL, estimated_value_minor INTEGER NOT NULL DEFAULT 0,
            notes TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL
        )""")
    business = BusinessPipeline(path, workspace=tmp_path / "workspace")
    lead_id = business.add_lead("Migrated", "Need", source="manual")
    lead = business.list_leads()[0]
    assert lead["id"] == lead_id
    assert lead["source"] == "manual"
    assert lead["source_url"] == ""
