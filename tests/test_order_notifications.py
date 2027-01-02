from __future__ import annotations

from contextlib import closing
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



def test_notification_cursor_drains_more_than_one_batch_without_skipping(tmp_path):
    orders = OrderStore(tmp_path / "orders.db")
    notifications = OrderNotificationStore(tmp_path / "astra.db")
    assert notifications.poll(orders, limit=1) == []

    [orders.create(payload(f"Klient {index}")) for index in range(505)]
    with orders._connection() as db:
        expected = [row["id"] for row in db.execute(
            "SELECT id FROM order_requests ORDER BY created_at ASC,id ASC"
        )]
    received = []
    for _ in range(510):
        batch = notifications.poll(orders, limit=50)
        received.extend(item["id"] for item in batch)
        if not batch:
            break

    assert received == expected
    assert notifications.poll(orders, limit=50) == []


def test_notification_cursor_uses_id_to_break_equal_timestamp_ties(tmp_path):
    orders = OrderStore(tmp_path / "orders.db")
    notifications = OrderNotificationStore(tmp_path / "astra.db")
    notifications.poll(orders)
    # Force identical timestamps to exercise the stable composite cursor.
    first_id = orders.create(payload("Klient A"))
    second_id = orders.create(payload("Klient B"))
    with orders._connection() as db:
        db.execute(
            "UPDATE order_requests SET created_at='2027-01-02T00:00:00+00:00' WHERE id IN (?,?)",
            (first_id, second_id),
        )
    found = notifications.poll(orders)
    assert {item["id"] for item in found} == {first_id, second_id}


def test_notification_store_rejects_order_store_without_cursor_support(tmp_path):
    notifications = OrderNotificationStore(tmp_path / "astra.db")
    class LegacyStore:
        def list_recent(self, limit=100):
            return []
    import pytest
    with pytest.raises(TypeError):
        notifications.poll(LegacyStore())



def test_notification_cursor_survives_store_restart(tmp_path):
    orders = OrderStore(tmp_path / "orders.db")
    database = tmp_path / "astra.db"
    notifications = OrderNotificationStore(database)
    notifications.poll(orders, limit=1)

    expected = [orders.create(payload(f"Klient {index}")) for index in range(3)]
    first_batch = notifications.poll(orders, limit=2)
    assert [item["id"] for item in first_batch] == expected[:2]

    restarted = OrderNotificationStore(database)
    second_batch = restarted.poll(orders, limit=2)
    assert [item["id"] for item in second_batch] == expected[2:]
    assert restarted.poll(orders, limit=2) == []



def test_notification_store_migrates_legacy_initialized_state_without_realerting_history(tmp_path):
    orders = OrderStore(tmp_path / "orders.db")
    old_ids = [orders.create(payload(f"History {index}")) for index in range(3)]
    database = tmp_path / "astra.db"
    legacy = OrderNotificationStore(database)
    # Recreate the pre-cursor schema state: initialized marker and IDs, but no cursor metadata.
    with closing(legacy._connect()) as db:
        db.execute("DELETE FROM order_notification_meta WHERE key!='initialized'")
        db.execute("DELETE FROM order_notification_state")
        db.executemany(
            "INSERT INTO order_notification_state(order_id,notified_at) VALUES (?,?)",
            [(item, "2027-01-01T00:00:00+00:00") for item in old_ids],
        )
        db.commit()

    upgraded = OrderNotificationStore(database)
    assert upgraded.poll(orders) == []
    new_id = orders.create(payload("After upgrade"))
    found = upgraded.poll(orders)
    assert [item["id"] for item in found] == [new_id]


def test_notification_store_migrates_empty_legacy_database_and_delivers_future_orders(tmp_path):
    orders = OrderStore(tmp_path / "orders.db")
    database = tmp_path / "astra.db"
    legacy = OrderNotificationStore(database)
    with legacy._connect() as db:
        db.execute(
            "INSERT OR IGNORE INTO order_notification_meta(key,value) VALUES ('initialized','legacy')"
        )
        db.execute("DELETE FROM order_notification_meta WHERE key='cursor_version'")
        db.commit()

    upgraded = OrderNotificationStore(database)
    assert upgraded.poll(orders) == []
    new_id = orders.create(payload("First after empty migration"))
    assert [item["id"] for item in upgraded.poll(orders)] == [new_id]
