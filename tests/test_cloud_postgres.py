from __future__ import annotations
import os
import uuid
import pytest
from api.cloud import CloudStore

@pytest.fixture(scope="module")
def store():
    url=os.environ.get("DATABASE_URL")
    if not url: pytest.skip("DATABASE_URL is not configured")
    value=CloudStore(url)
    value.initialize()
    value.initialize()
    return value

def _customer(store):
    suffix=uuid.uuid4().hex
    return store.register(f"customer-{suffix}@example.test","strong-password-123",f"Customer {suffix[:8]}")

def test_postgres_tenant_isolation_and_admin_status(store):
    first=_customer(store)
    second=_customer(store)
    payload={"name":"Customer One","service":"website","detail":"landing","style":"modern",
             "description":"test","requirements":{},"complexity":"simple"}
    first_order=store.create_order(first,payload,(10000,20000))
    second_order=store.create_order(second,payload,(10000,20000))
    first_rows=store.list_orders(first)
    second_rows=store.list_orders(second)
    assert [str(row["id"]) for row in first_rows]==[first_order]
    assert [str(row["id"]) for row in second_rows]==[second_order]
    assert store.update_status(first,first_order,"won") is False
    admin_email=f"admin-{uuid.uuid4().hex}@example.test"
    store.bootstrap_admin(admin_email,"a-very-strong-admin-password")
    admin_row=store.find_user(admin_email)
    admin={k:admin_row[k] for k in ("id","tenant_id","email","role")}
    assert admin["role"]=="admin"
    assert store.update_status(admin,first_order,"reviewed") is True
    assert store.list_orders(first)[0]["status"]=="reviewed"
    assert len(store.list_orders(admin))>=2

def test_postgres_sessions_store_only_token_hash(store):
    user=_customer(store)
    token=uuid.uuid4().hex+uuid.uuid4().hex[:11]
    csrf=uuid.uuid4().hex+uuid.uuid4().hex[:11]
    store.session_create(token,csrf,user["id"])
    session=store.session_get(token)
    assert session is not None
    assert str(session["id"])==user["id"]
    assert session["csrf_hash"] != csrf
    store.session_delete(token)
    assert store.session_get(token) is None
