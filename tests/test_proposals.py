from __future__ import annotations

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
