from __future__ import annotations

from api.order_intake import OrderStore
from business.order_notifications import OrderNotificationStore


def payload(name: str = "Jan Kowalski") -> dict:
    return {
        "name": name,
        "email": "jan@example.com",
        "service": "website",
        "detail": "landing",
        "style": "modern",
        "description": "Strona informacyjna",
        "complexity": "simple",
        "requirements": {"pages": "Start", "features": "Kontakt"},
    }


def test_first_poll_seeds_existing_orders_without_alert(tmp_path):
    orders = OrderStore(tmp_path / "orders.db")
    orders.create(payload())
    notifications = OrderNotificationStore(tmp_path / "astra.db")

    assert notifications.poll(orders) == []
    assert notifications.poll(orders) == []


def test_new_order_is_notified_exactly_once(tmp_path):
    orders = OrderStore(tmp_path / "orders.db")
    notifications = OrderNotificationStore(tmp_path / "astra.db")
    assert notifications.poll(orders) == []

    order_id = orders.create(payload("Nowy Klient"))
    first = notifications.poll(orders)
    assert len(first) == 1
    assert first[0]["id"] == order_id
    assert first[0]["name"] == "Nowy Klient"
    assert notifications.poll(orders) == []


def test_multiple_new_orders_are_returned_oldest_first(tmp_path):
    orders = OrderStore(tmp_path / "orders.db")
    notifications = OrderNotificationStore(tmp_path / "astra.db")
    notifications.poll(orders)

    first_id = orders.create(payload("Klient 1"))
    second_id = orders.create(payload("Klient 2"))
    found = notifications.poll(orders)

    assert [item["id"] for item in found] == [first_id, second_id]


def test_notification_limit_is_validated(tmp_path):
    orders = OrderStore(tmp_path / "orders.db")
    notifications = OrderNotificationStore(tmp_path / "astra.db")
    import pytest
    for invalid in (0, 501, True, "10"):
        with pytest.raises(ValueError):
            notifications.poll(orders, limit=invalid)
