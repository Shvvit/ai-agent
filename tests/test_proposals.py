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

    approved = proposals.update_status(proposal_id, "approved", confirmation="APPROVE")
    assert approved["status"] == "approved"
    assert proposals.get(proposal_id)["status"] == "approved"
    history = business.list_lead_events(lead_id)
    assert history[-1]["event_type"] == "proposal.approved"
    assert "zatwierdzono" in history[-1]["summary"]
    with pytest.raises(ValueError, match="rozstrzygnięta"):
        proposals.update_status(proposal_id, "rejected", confirmation="REJECT")
    with pytest.raises(ValueError):
        proposals.update_status(proposal_id, "draft", confirmation="REJECT")
    with pytest.raises(ValueError):
        proposals.update_status(proposal_id, "rejected", expected_status="approved", confirmation="REJECT")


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



def test_proposal_decision_requires_explicit_confirmation_and_records_snapshot(tmp_path):
    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    lead_id = business.add_lead("Acme", "Website")
    proposals = ProposalManager(tmp_path / "astra.db", workspace=workspace)
    proposal_id, _ = proposals.create(
        lead_id, title="Offer", scope="Approved scope", deliverables="Deliverable",
        price_minor=25000,
    )
    with pytest.raises(ValueError, match="APPROVE"):
        proposals.update_status(proposal_id, "approved", confirmation="yes")
    assert proposals.get(proposal_id)["status"] == "draft"

    approved = proposals.update_status(proposal_id, "approved", confirmation="APPROVE", actor="owner")
    decision = proposals.get_decision(proposal_id)
    assert approved["status"] == "approved"
    assert decision["decision"] == "approved"
    assert decision["actor"] == "owner"
    assert len(decision["snapshot_sha256"]) == 64
    assert len(decision["scope_sha256"]) == 64
    assert proposals.verify_decision(proposal_id) is True


def test_proposal_scope_revision_preserves_approved_version_and_requires_new_approval(tmp_path):
    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    lead_id = business.add_lead("Acme", "Website")
    proposals = ProposalManager(tmp_path / "astra.db", workspace=workspace)
    original_id, _ = proposals.create(
        lead_id, title="Offer v1", scope="Original scope", deliverables="Original result",
        price_minor=25000,
    )
    with pytest.raises(ValueError, match="zatwierdzonej"):
        proposals.create_revision(
            original_id, change_summary="Client requested new page",
            title="Offer v2", scope="Updated scope", deliverables="Updated result",
            price_minor=30000,
        )
    proposals.update_status(original_id, "approved", confirmation="APPROVE")
    revision_id, _ = proposals.create_revision(
        original_id, change_summary="Client requested an additional page\nand revised scope",
        title="Offer v2", scope="Updated scope", deliverables="Updated result",
        price_minor=30000,
    )
    assert proposals.get(original_id)["scope"] == "Original scope"
    assert proposals.get(original_id)["status"] == "approved"
    assert proposals.get(revision_id)["status"] == "draft"
    history = proposals.list_revisions(original_id)
    assert len(history) == 1
    assert history[0]["previous_proposal_id"] == original_id
    assert history[0]["new_proposal_id"] == revision_id
    assert "additional page" in history[0]["change_summary"]
    assert proposals.verify_decision(original_id) is True
    assert proposals.verify_decision(revision_id) is False
    proposals.update_status(revision_id, "approved", confirmation="APPROVE")
    assert proposals.verify_decision(revision_id) is True


def test_proposal_decision_detects_tampered_scope_and_blocks_revision(tmp_path):
    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    lead_id = business.add_lead("Acme", "Website")
    proposals = ProposalManager(tmp_path / "astra.db", workspace=workspace)
    proposal_id, _ = proposals.create(
        lead_id, title="Offer", scope="Original scope", deliverables="Result", price_minor=1000
    )
    proposals.update_status(proposal_id, "approved", confirmation="APPROVE")
    with proposals._connection() as db:
        db.execute("UPDATE proposals SET scope=? WHERE id=?", ("tampered scope", proposal_id))
    assert proposals.verify_decision(proposal_id) is False
    with pytest.raises(ValueError, match="niezgodna"):
        proposals.create_revision(
            proposal_id, change_summary="Attempt after tampering",
            title="Offer v2", scope="New scope", deliverables="New result", price_minor=2000,
        )


def test_proposal_revision_requires_bounded_change_summary_and_verified_parent(tmp_path):
    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    lead_id = business.add_lead("Acme", "Website")
    proposals = ProposalManager(tmp_path / "astra.db", workspace=workspace)
    proposal_id, _ = proposals.create(
        lead_id, title="Offer", scope="Scope", deliverables="Result", price_minor=1000
    )
    proposals.update_status(proposal_id, "approved", confirmation="APPROVE")
    with pytest.raises(ValueError):
        proposals.create_revision(
            proposal_id, change_summary="", title="v2", scope="Scope 2",
            deliverables="Result 2", price_minor=1200,
        )
    with pytest.raises(ValueError):
        proposals.update_status(proposal_id, "rejected", confirmation="REJECT")


def test_proposal_decision_is_single_writer_under_concurrent_attempts(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    lead_id = business.add_lead("Acme", "Website")
    proposals = ProposalManager(tmp_path / "astra.db", workspace=workspace)
    proposal_id, _ = proposals.create(
        lead_id, title="Offer", scope="Scope", deliverables="Result", price_minor=1000
    )

    def decide():
        try:
            return proposals.update_status(
                proposal_id, "approved", confirmation="APPROVE"
            )["status"]
        except ValueError:
            return "already-decided"

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: decide(), range(2)))
    assert results.count("approved") == 1
    assert results.count("already-decided") == 1
    assert proposals.verify_decision(proposal_id) is True


def test_proposal_decision_and_revision_reject_invalid_unicode_actor_or_summary(tmp_path):
    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    lead_id = business.add_lead("Acme", "Website")
    proposals = ProposalManager(tmp_path / "astra.db", workspace=workspace)
    proposal_id, _ = proposals.create(
        lead_id, title="Offer", scope="Scope", deliverables="Result", price_minor=1000
    )
    with pytest.raises(ValueError):
        proposals.update_status(
            proposal_id, "approved", confirmation="APPROVE", actor="\ud800"
        )
    assert proposals.get(proposal_id)["status"] == "draft"
    proposals.update_status(proposal_id, "approved", confirmation="APPROVE")
    with pytest.raises(ValueError):
        proposals.create_revision(
            proposal_id, change_summary="\ud800", title="Offer v2",
            scope="New scope", deliverables="New result", price_minor=1200,
        )


def test_proposal_decision_and_revision_ledgers_are_append_only(tmp_path):
    import sqlite3

    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    lead_id = business.add_lead("Acme", "Website")
    proposals = ProposalManager(tmp_path / "astra.db", workspace=workspace)
    original_id, _ = proposals.create(
        lead_id, title="Offer v1", scope="Scope v1", deliverables="Result v1", price_minor=1000
    )
    proposals.update_status(original_id, "approved", confirmation="APPROVE")
    revision_id, _ = proposals.create_revision(
        original_id, change_summary="Customer asked for one extra page",
        title="Offer v2", scope="Scope v2", deliverables="Result v2", price_minor=1200,
    )
    decision = proposals.get_decision(original_id)
    revision = proposals.list_revisions(original_id)[0]
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        with proposals._connection() as db:
            db.execute(
                "UPDATE proposal_decisions SET actor='tampered' WHERE proposal_id=?",
                (original_id,),
            )
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        with proposals._connection() as db:
            db.execute("DELETE FROM proposal_revisions WHERE id=?", (revision["id"],))
    assert proposals.verify_decision(original_id) is True
    assert proposals.get(revision_id)["status"] == "draft"
