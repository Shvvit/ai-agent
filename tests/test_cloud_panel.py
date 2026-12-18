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


def test_admin_panel_keeps_status_selection_in_sync_after_update():
    source = PANEL.read_text(encoding="utf-8")
    assert "order.status = select.value" in source
    assert "statusLabels[select.value]" in source
