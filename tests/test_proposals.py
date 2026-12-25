from __future__ import annotations

import os
import pytest

from business.pipeline import BusinessPipeline
from business.proposals import ProposalManager


def test_proposal_draft_is_linked_to_lead_and_written_inside_workspace(tmp_path):
    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    lead_id = business.add_lead("Example <Company>", "Website refresh")
    proposals = ProposalManager(tmp_path / "astra.db", workspace=workspace)

    proposal_id, relative = proposals.create(
        lead_id,
        title="Website proposal",
        scope="Build a responsive landing page",
        deliverables="HTML source and handover notes",
        price_minor=125000,
        currency="pln",
    )

    artifact = workspace / relative
    text = artifact.read_text(encoding="utf-8")
    row = proposals.list(lead_id)[0]
    assert row["id"] == proposal_id
    assert row["status"] == "draft"
    assert row["price_minor"] == 125000
    assert row["currency"] == "PLN"
    assert "Example &lt;Company&gt;" in text
    assert "1,250.00 PLN" in text or "1250.00 PLN" in text
    assert "not sent" not in text.lower()


def test_proposal_rejects_unknown_lead_and_invalid_values(tmp_path):
    workspace = tmp_path / "workspace"
    BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    proposals = ProposalManager(tmp_path / "astra.db", workspace=workspace)

    with pytest.raises(KeyError):
        proposals.create(
            "missing", title="Title", scope="Scope", deliverables="Deliverable",
            price_minor=1000,
        )

    lead_id = BusinessPipeline(tmp_path / "astra.db", workspace=workspace).add_lead("Acme", "App")
    with pytest.raises(ValueError):
        proposals.create(
            lead_id, title="Title", scope="Scope", deliverables="Deliverable",
            price_minor=-1,
        )
    with pytest.raises(ValueError):
        proposals.create(
            lead_id, title="Title", scope="Scope", deliverables="Deliverable",
            price_minor=1000, currency="TOOLONG",
        )
    with pytest.raises(ValueError):
        proposals.create(
            lead_id, title="Title", scope="Scope", deliverables="Deliverable",
            price_minor=1000, valid_days=0,
        )


def test_proposal_path_is_generated_not_user_controlled(tmp_path):
    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    lead_id = business.add_lead("Acme", "Automation")
    proposals = ProposalManager(tmp_path / "astra.db", workspace=workspace)
    _, relative = proposals.create(
        lead_id, title="../escape", scope="scope", deliverables="result", price_minor=5000
    )
    assert relative.startswith("proposals/")
    assert (workspace / relative).is_file()
    assert not (tmp_path / "escape").exists()


def test_proposal_status_decision_is_atomic_and_terminal(tmp_path):
    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    lead_id = business.add_lead("Acme", "Website")
    proposals = ProposalManager(tmp_path / "astra.db", workspace=workspace)
    proposal_id, _ = proposals.create(
        lead_id, title="Offer", scope="Scope", deliverables="Result", price_minor=25000
    )

    approved = proposals.update_status(proposal_id, "approved")
    assert approved["status"] == "approved"
    assert proposals.get(proposal_id)["status"] == "approved"
    history = business.list_lead_events(lead_id)
    assert history[-1]["event_type"] == "proposal.approved"
    assert "zatwierdzono" in history[-1]["summary"]
    with pytest.raises(ValueError, match="rozstrzygnięta"):
        proposals.update_status(proposal_id, "rejected")
    with pytest.raises(ValueError):
        proposals.update_status(proposal_id, "draft")
    with pytest.raises(ValueError):
        proposals.update_status(proposal_id, "rejected", expected_status="approved")


def test_proposal_listing_is_bounded_and_supports_stable_pages(tmp_path):
    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    lead_id = business.add_lead("Acme", "Website")
    proposals = ProposalManager(tmp_path / "astra.db", workspace=workspace)
    identifiers = []
    for index in range(3):
        identifier, _ = proposals.create(
            lead_id, title=f"Offer {index}", scope="Scope", deliverables="Result",
            price_minor=1000 + index,
        )
        identifiers.append(identifier)

    first = proposals.list(lead_id, limit=2)
    second = proposals.list(lead_id, limit=2, offset=2)
    assert len(first) == 2
    assert len(second) == 1
    assert {row["id"] for row in first + second} == set(identifiers)
    assert proposals.list(lead_id, limit=1) == first[:1]


@pytest.mark.parametrize("kwargs", [
    {"limit": 0}, {"limit": 201}, {"limit": True},
    {"offset": -1}, {"offset": True}, {"offset": 1_000_001},
])
def test_proposal_listing_rejects_invalid_bounds(tmp_path, kwargs):
    workspace = tmp_path / "workspace"
    BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    proposals = ProposalManager(tmp_path / "astra.db", workspace=workspace)
    with pytest.raises(ValueError):
        proposals.list(**kwargs)


def test_proposal_lookup_rejects_path_like_ids_and_reports_missing_records(tmp_path):
    workspace = tmp_path / "workspace"
    BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    proposals = ProposalManager(tmp_path / "astra.db", workspace=workspace)
    with pytest.raises(ValueError):
        proposals.get("../outside")
    with pytest.raises(KeyError):
        proposals.get("00000000-0000-4000-8000-000000000000")
    with pytest.raises(ValueError):
        proposals.update_status("../outside", "approved")


def test_proposal_artifact_reader_is_bounded_and_rejects_symlinks(tmp_path):
    if os.name == "nt":
        pytest.skip("Symlink creation is not guaranteed on Windows runners.")
    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    lead_id = business.add_lead("Acme", "Website")
    proposals = ProposalManager(tmp_path / "astra.db", workspace=workspace)
    proposal_id, relative = proposals.create(
        lead_id, title="Safe offer", scope="Scope", deliverables="Result", price_minor=1000
    )
    artifact = workspace / relative
    assert "Safe offer" in proposals.read_artifact(proposal_id)

    artifact.unlink()
    outside = tmp_path / "outside.md"
    outside.write_text("private", encoding="utf-8")
    artifact.symlink_to(outside)
    with pytest.raises((ValueError, OSError)):
        proposals.read_artifact(proposal_id)
    assert outside.read_text(encoding="utf-8") == "private"


def test_proposal_artifact_reader_rejects_oversized_and_missing_files(tmp_path):
    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    lead_id = business.add_lead("Acme", "Website")
    proposals = ProposalManager(tmp_path / "astra.db", workspace=workspace)
    proposal_id, relative = proposals.create(
        lead_id, title="Offer", scope="Scope", deliverables="Result", price_minor=1000
    )
    artifact = workspace / relative
    artifact.write_bytes(b"x" * (128 * 1024 + 1))
    with pytest.raises(ValueError):
        proposals.read_artifact(proposal_id)
    artifact.unlink()
    with pytest.raises(ValueError):
        proposals.read_artifact(proposal_id)


@pytest.mark.parametrize("currency", ["PLŁ", "ßßß", "PLN1", "PL"])
def test_proposal_rejects_non_ascii_or_malformed_currency(tmp_path, currency):
    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    lead_id = business.add_lead("Acme", "Website")
    proposals = ProposalManager(tmp_path / "astra.db", workspace=workspace)
    with pytest.raises(ValueError):
        proposals.create(
            lead_id, title="Offer", scope="Scope", deliverables="Result",
            price_minor=1000, currency=currency,
        )


@pytest.mark.parametrize("field,value", [
    ("title", "Bad\x00title"),
    ("scope", "Bad\x7fscope"),
    ("deliverables", "Bad\x01result"),
])
def test_proposal_rejects_control_characters_in_content(tmp_path, field, value):
    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    lead_id = business.add_lead("Acme", "Website")
    proposals = ProposalManager(tmp_path / "astra.db", workspace=workspace)
    values = {"title": "Offer", "scope": "Scope", "deliverables": "Result"}
    values[field] = value
    with pytest.raises(ValueError):
        proposals.create(lead_id, **values, price_minor=1000)


def test_proposal_rejects_malformed_lead_reference_before_sql(tmp_path):
    workspace = tmp_path / "workspace"
    BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    proposals = ProposalManager(tmp_path / "astra.db", workspace=workspace)
    with pytest.raises(ValueError):
        proposals.create(
            "bad\x00lead", title="Offer", scope="Scope", deliverables="Result",
            price_minor=1000,
        )
