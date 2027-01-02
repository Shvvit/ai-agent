from __future__ import annotations

from pathlib import Path


PANEL = Path(__file__).resolve().parents[1] / "web" / "panel.js"


def test_customer_panel_renders_order_details_without_html_injection():
    source = PANEL.read_text(encoding="utf-8")
    assert 'document.createElement("details")' in source
    assert 'order.description' in source
    assert 'order.requirements' in source
    assert 'order.estimate_min_minor' in source
    assert 'order.estimate_max_minor' in source
    assert 'description.textContent = String(value)' in source
    assert "innerHTML" not in source
    assert "eval(" not in source


def test_admin_panel_exposes_only_valid_next_statuses_and_reloads_after_update():
    source = PANEL.read_text(encoding="utf-8")
    assert "const statusTransitions = {" in source
    assert "const availableStatuses = [order.status, ...(statusTransitions[order.status] || [])]" in source
    assert "for (const value of availableStatuses)" in source
    assert "if (availableStatuses.length > 1) item.append(select)" in source
    assert "select.disabled = true" in source
    assert "await loadOrders(role)" in source



def test_admin_panel_can_create_a_server_side_checkout_link_safely():
    source = PANEL.read_text(encoding="utf-8")
    assert '"/checkout"' in source
    assert 'amount_minor: minor' in source
    assert 'paymentButton.disabled = true' in source
    assert 'link.rel = "noopener noreferrer"' in source
    assert "innerHTML" not in source


def test_registration_is_not_advertised_while_public_signup_is_disabled():
    panel = (Path(__file__).resolve().parents[1] / "web" / "panel.html").read_text(encoding="utf-8")
    source = PANEL.read_text(encoding="utf-8")
    assert 'id="register"' not in panel
    assert "Publiczne zakładanie kont jest obecnie wyłączone" in panel
    assert 'href="/zamowienie/"' in panel
    assert '$("register").addEventListener' not in source

    assert "albo utwórz konto klienta" not in panel
