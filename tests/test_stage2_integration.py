from __future__ import annotations

import io
import json
import zipfile

from api.order_intake import OrderIntakeApp, OrderStore
from business.pipeline import BusinessPipeline
from business.proposals import ProposalManager


def _submit_order(app: OrderIntakeApp, payload: dict, remote_addr: str = "127.0.0.1") -> tuple[str, dict]:
    body = json.dumps(payload).encode("utf-8")
    environ = {
        "REQUEST_METHOD": "POST",
        "PATH_INFO": "/api/orders",
        "CONTENT_TYPE": "application/json",
        "CONTENT_LENGTH": str(len(body)),
        "REMOTE_ADDR": remote_addr,
        "HTTP_HOST": "127.0.0.1:8765",
        "wsgi.url_scheme": "http",
        "wsgi.input": io.BytesIO(body),
    }
    result = {}
    def start_response(status, headers):
        result["status"] = status
        result["headers"] = dict(headers)
    response = json.loads(b"".join(app(environ, start_response)))
    return result["status"], response


def test_stage2_order_to_crm_proposal_and_product_handover(tmp_path):
    order_store = OrderStore(tmp_path / "orders.db")
    api = OrderIntakeApp(order_store)
    status, receipt = _submit_order(api, {
        "name": "Przykładowa Firma",
        "email": "kontakt@example.test",
        "service": "website",
        "detail": "business",
        "style": "modern",
        "description": "Strona usług lokalnej firmy",
        "complexity": "standard",
        "requirements": {"pages": "Start, Oferta, Kontakt", "features": "Formularz kontaktowy"},
        "consent": True,
    })
    assert status == "201 Created"
    order = order_store.get_by_id(receipt["id"])
    assert order is not None and order["status"] == "new"

    workspace = tmp_path / "workspace"
    business = BusinessPipeline(tmp_path / "astra.db", workspace=workspace)
    need = f"{order['service']}/{order['detail']}: {order['description']}"
    lead_id = business.add_lead(order["name"], need, contact=order["email"],
                                estimated_value_minor=order["estimate_max_minor"])
    assert order_store.link_lead(order["id"], lead_id) is True
    assert order_store.link_lead(order["id"], lead_id) is False

    proposals = ProposalManager(tmp_path / "astra.db", workspace=workspace)
    proposal_id, proposal_path = proposals.create(
        lead_id, title="Oferta strony firmowej",
        scope="Responsywna strona z formularzem kontaktowym",
        deliverables="Pliki strony i instrukcja przekazania",
        price_minor=order["estimate_max_minor"],
    )
    assert proposals.list(lead_id)[0]["id"] == proposal_id
    assert (workspace / proposal_path).is_file()

    product_id = business.create_product("Demo strony firmowej", "Wersja demonstracyjna")
    assert business.advance_product(product_id) == "scoped"
    assert business.advance_product(product_id) == "building"
    artifact = business.build_static_site(product_id, headline="Przykładowa Firma",
                                          body="Usługi i kontakt")
    assert business.advance_product(product_id, qa_notes="Automatyczna kontrola HTML zaliczona") == "qa"
    assert business.advance_product(product_id, qa_notes="Operator potwierdził przegląd demo") == "ready"
    package = business.create_delivery_package(product_id)
    with zipfile.ZipFile(workspace / package) as archive:
        assert set(archive.namelist()) == {"index.html", "HANDOVER.md", "manifest.json"}
        assert archive.testzip() is None
        assert archive.read("index.html") == (workspace / artifact).read_bytes()
    assert business.advance_product(product_id, approved_delivery=True) == "delivered"
    assert (workspace / package).stat().st_size < 2 * 1024 * 1024


def test_stage2_order_intake_resource_smoke_for_many_distinct_clients(tmp_path):
    import time
    import tracemalloc

    store = OrderStore(tmp_path / "orders.db")
    api = OrderIntakeApp(store)
    tracemalloc.start()
    try:
        started = time.perf_counter()
        for index in range(100):
            status, receipt = _submit_order(api, {
                "name": f"Firma testowa {index}",
                "email": f"client-{index}@example.test",
                "service": "website",
                "detail": "business",
                "style": "modern",
                "description": "Strona usług lokalnej firmy",
                "complexity": "standard",
                "requirements": {"pages": "Start, Oferta, Kontakt"},
                "consent": True,
            }, remote_addr=f"127.0.0.{index + 1}")
            assert status == "201 Created"
            assert receipt["status"] == "received"
        elapsed = time.perf_counter() - started
        _, peak_bytes = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert len(store.list_recent(limit=100)) == 100
    # Keep a generous cross-platform CI ceiling; this is a smoke regression guard, not a microbenchmark.
    assert elapsed < 45.0
    assert peak_bytes < 64 * 1024 * 1024
