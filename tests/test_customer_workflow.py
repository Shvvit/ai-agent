from __future__ import annotations

import zipfile

from business.pipeline import BusinessPipeline
from business.proposals import ProposalManager


def test_local_customer_workflow_from_lead_to_verified_handover(tmp_path):
    """Exercise the complete local sales-to-delivery path without external side effects."""
    database = tmp_path / "astra.db"
    workspace = tmp_path / "workspace"
    business = BusinessPipeline(database, workspace=workspace)

    lead_id = business.add_lead(
        "Przykładowa Firma",
        "Potrzebna jest responsywna strona prezentująca usługi.",
        contact="owner@example.test",
        estimated_value_minor=149900,
        source="manual",
    )
    business.record_lead_event(lead_id, "brief.confirmed", "Testowy brief został ręcznie potwierdzony.")
    business.update_lead(lead_id, "qualified", "Zakres testowy jest wystarczająco określony.")
    task_id = business.add_lead_task(lead_id, "Przygotować zakres i ofertę")

    proposals = ProposalManager(database, workspace=workspace)
    proposal_id, proposal_path = proposals.create(
        lead_id,
        title="Strona internetowa — oferta testowa",
        scope="Responsywna strona statyczna z sekcją usług i kontaktem.",
        deliverables="Źródła HTML, paczka ZIP i manifest integralności.",
        price_minor=149900,
        currency="PLN",
    )
    assert (workspace / proposal_path).is_file()
    assert proposals.get(proposal_id)["status"] == "draft"
    approved = proposals.update_status(proposal_id, "approved", confirmation="APPROVE")
    assert approved["status"] == "approved"
    business.update_lead(lead_id, "proposal", "Szkic oferty zatwierdzony w symulacji testowej.")

    product_id = business.create_product(
        "Strona — Przykładowa Firma",
        "Testowy produkt powiązany z lokalnym rekordem CRM.",
    )
    assert business.advance_product(product_id) == "scoped"
    assert business.advance_product(product_id) == "building"
    artifact = business.build_static_site(
        product_id,
        headline="Usługi dla Twojej firmy",
        body="Przykładowa strona testowa. Dane nie opisują prawdziwego klienta.",
        cta_label="Wróć do sekcji kontaktu",
        cta_url="#contact",
        style="modern",
        services=("Strony internetowe", "Opieka techniczna"),
    )
    assert business.advance_product(product_id, qa_notes="Ręczny zakres i treść sprawdzone w teście.") == "qa"
    assert business.advance_product(product_id, qa_notes="Automatyczne QA HTML zakończone poprawnie.") == "ready"

    package_path = business.create_delivery_package_v2(product_id)
    verification = business.verify_delivery_package_v2(product_id)
    assert verification["passed"] is True
    assert verification["entries"] == ["index.html"]
    with zipfile.ZipFile(workspace / package_path) as archive:
        assert archive.read("index.html") == (workspace / artifact).read_bytes()
        assert "manifest.json" in archive.namelist()

    assert business.advance_product(product_id, approved_delivery=True) == "delivered"
    business.update_lead_task(task_id, "done")
    assert business.list_lead_tasks(lead_id, status="done")[0]["id"] == task_id
    assert proposals.get(proposal_id)["status"] == "approved"
    assert business.list_products()[0]["status"] == "delivered"
    assert any(event["event_type"] == "proposal.approved" for event in business.list_lead_events(lead_id))
