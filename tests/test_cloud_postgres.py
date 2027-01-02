from __future__ import annotations
import os
import hashlib
import uuid
import pytest
from api.cloud import CloudConfigError, CloudStore, token_hash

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
             "description":"test","requirements":{"pages":"Start","features":"Form"},"complexity":"simple"}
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

def test_postgres_admin_bootstrap_fails_closed_on_identity_conflict(store):
    customer = _customer(store)
    with pytest.raises(CloudConfigError, match="non-admin account"):
        store.bootstrap_admin(customer["email"], "a-very-strong-admin-password")
    email = f"bootstrap-{uuid.uuid4().hex}@example.test"
    password = "a-very-strong-admin-password"
    store.bootstrap_admin(email, password)
    store.bootstrap_admin(email, password)
    with pytest.raises(CloudConfigError, match="does not match"):
        store.bootstrap_admin(email, "a-different-strong-admin-password")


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


def test_postgres_order_enqueues_and_worker_completes_review(store):
    from api.cloud_worker import review_order
    customer = _customer(store)
    payload = {
        "name": "Queue Customer", "service": "website", "detail": "landing",
        "style": "modern", "description": "A concise landing page",
        "requirements": {"pages": "Start", "features": "Form"}, "complexity": "simple",
    }
    order_id = store.create_order(customer, payload, (10000, 20000))
    worker_id = "pytest-cloud-worker"
    job = store.claim_job(worker_id, lease_seconds=60, order_id=order_id)
    assert job is not None
    assert job["job_type"] == "order_intake_review"
    assert str(job["order_id"]) == order_id
    result = review_order(job["payload"])
    assert store.complete_job(job["id"], job["lease_owner"], result) is True
    reviewed_order = store.list_orders(customer)[0]
    assert reviewed_order["status"] == "reviewed"
    assert reviewed_order["intake_review"]["kind"] == "order_intake_review"
    assert reviewed_order["intake_review"]["next_action"] == "prepare_human_approved_proposal"
    assert store.complete_job(job["id"], job["lease_owner"], result) is False


def test_postgres_cloud_job_claim_is_exclusive(store):
    customer = _customer(store)
    payload = {
        "name": "Concurrent Customer", "service": "website", "detail": "landing",
        "style": "modern", "description": "", "requirements": {"pages": "Start", "features": "Form"},
        "complexity": "simple",
    }
    order_id = store.create_order(customer, payload, (10000, 20000))
    first = store.claim_job("worker-a", lease_seconds=60, order_id=order_id)
    second = store.claim_job("worker-b", lease_seconds=60, order_id=order_id)
    assert first is not None
    assert second is None


def test_postgres_expired_worker_cannot_complete_job(store):
    customer = _customer(store)
    payload = {
        "name": "Expired Lease", "service": "website", "detail": "landing",
        "style": "modern", "description": "", "requirements": {"pages": "1", "features": "contact"},
        "complexity": "simple",
    }
    order_id = store.create_order(customer, payload, (10000, 20000))
    job = store.claim_job("expired-worker", lease_seconds=30, order_id=order_id)
    assert job is not None
    with store.connect() as db:
        db.execute("UPDATE cloud_jobs SET lease_until=now()-interval '1 second' WHERE id=%s", (job["id"],))
    assert store.complete_job(job["id"], job["lease_owner"], {"kind": "late"}) is False
    store.recover_expired_jobs()
    with store.connect() as db:
        db.execute("UPDATE cloud_jobs SET available_at=now()-interval '1 second' WHERE id=%s", (job["id"],))
    reclaimed = store.claim_job("expired-worker", lease_seconds=60, order_id=order_id)
    assert reclaimed is not None
    assert reclaimed["lease_owner"] != job["lease_owner"]
    assert store.complete_job(job["id"], job["lease_owner"], {"kind": "stale"}) is False
    assert store.complete_job(reclaimed["id"], reclaimed["lease_owner"], {"kind": "fresh"}) is True



def test_postgres_stripe_payment_request_is_idempotent_and_ledgered_once(store):
    customer = _customer(store)
    payload = {
        "name": "Stripe Customer", "service": "website", "detail": "landing",
        "style": "modern", "description": "Payment integration test",
        "requirements": {"pages": "Start", "features": "Form"}, "complexity": "simple",
    }
    order_id = store.create_order(customer, payload, (10000, 20000))
    admin_email = f"payments-{uuid.uuid4().hex}@example.test"
    store.bootstrap_admin(admin_email, "a-very-strong-admin-password")
    admin_row = store.find_user(admin_email)
    admin = {k: admin_row[k] for k in ("id", "tenant_id", "email", "role")}
    assert store.update_status(admin, order_id, "reviewed") is True
    assert store.update_status(admin, order_id, "proposal") is True
    payment = store.create_payment_request(admin, order_id, 12500)
    assert payment["amount_minor"] == 12500
    repeated = store.create_payment_request(admin, order_id, 12500)
    assert repeated["id"] == payment["id"]
    with pytest.raises(ValueError, match="pending_payment_request_exists"):
        store.create_payment_request(admin, order_id, 15000)
    session_id = "cs_test_" + uuid.uuid4().hex
    checkout_url = "https://checkout.stripe.com/c/pay/" + session_id
    for invalid_url in (
        "https://evil.example/c/pay/" + session_id,
        "https://checkout.stripe.com:444/c/pay/" + session_id,
        "https://checkout.stripe.com/c/pay/another-session",
        "https://user@checkout.stripe.com/c/pay/" + session_id,
    ):
        with pytest.raises(ValueError, match="invalid_checkout_session"):
            store.attach_checkout_session(payment["id"], session_id, invalid_url)
    store.attach_checkout_session(payment["id"], session_id, checkout_url)
    event = {
        "event_id": "evt_" + uuid.uuid4().hex,
        "session_id": session_id,
        "payment_intent_id": "pi_" + uuid.uuid4().hex,
        "payment_request_id": payment["id"],
        "order_id": order_id,
        "amount_minor": 12500,
        "currency": "PLN",
    }
    first = store.complete_stripe_checkout(event)
    second = store.complete_stripe_checkout(event)
    assert first["recorded"] is True
    assert second["duplicate"] is True
    different_intent = {**event, "payment_intent_id": "pi_" + uuid.uuid4().hex}
    with pytest.raises(ValueError, match="payment_already_settled_with_different_checkout"):
        store.complete_stripe_checkout(different_intent)
    assert store.list_orders(customer)[0]["status"] == "won"
    with store.connect() as db:
        ledger = db.execute("SELECT COUNT(*) AS count FROM cloud_finance_ledger WHERE payment_request_id=%s", (uuid.UUID(payment["id"]),)).fetchone()
        events = db.execute("SELECT COUNT(*) AS count FROM cloud_payment_events WHERE payment_request_id=%s", (uuid.UUID(payment["id"]),)).fetchone()
    assert ledger["count"] == 1
    assert events["count"] == 1


def test_postgres_payment_request_requires_admin_and_proposal_status(store):
    customer = _customer(store)
    payload = {
        "name": "Not Yet Proposed", "service": "website", "detail": "landing",
        "style": "modern", "description": "", "requirements": {"pages": "Start", "features": "Form"},
        "complexity": "simple",
    }
    order_id = store.create_order(customer, payload, (10000, 20000))
    with pytest.raises(PermissionError):
        store.create_payment_request(customer, order_id, 12500)
    admin_email = f"payment-admin-{uuid.uuid4().hex}@example.test"
    store.bootstrap_admin(admin_email, "a-very-strong-admin-password")
    row = store.find_user(admin_email)
    admin = {k: row[k] for k in ("id", "tenant_id", "email", "role")}
    with pytest.raises(ValueError, match="order_must_be_proposal"):
        store.create_payment_request(admin, order_id, 12500)
    with pytest.raises(ValueError, match="invalid_payment_amount"):
        store.create_payment_request(admin, order_id, True)



def test_postgres_public_lead_is_saved_and_visible_only_to_admin(store):
    payload = {
        "name":"Public Lead","email":f"lead-{uuid.uuid4().hex}@example.test",
        "service":"website","detail":"landing","style":"modern","description":"Public inquiry",
        "requirements":{"pages":"Start","features":"Contact"},"complexity":"simple",
    }
    estimate=(10000,20000)
    lead_id=store.create_public_lead(payload,estimate)
    admin_email=f"lead-admin-{uuid.uuid4().hex}@example.test"
    store.bootstrap_admin(admin_email,"a-very-strong-admin-password")
    row=store.find_user(admin_email)
    admin={k:row[k] for k in ("id","tenant_id","email","role")}
    leads=store.list_public_leads(admin)
    assert any(str(lead["id"])==lead_id and lead["email"]==payload["email"] for lead in leads)
    with pytest.raises(PermissionError):
        store.list_public_leads(_customer(store))



def test_postgres_paypal_capture_is_tenant_bound_and_ledgered_once(store):
    customer = _customer(store)
    payload = {
        "name": "PayPal Customer", "service": "website", "detail": "landing",
        "style": "modern", "description": "PayPal Sandbox settlement test",
        "requirements": {"pages": "Start", "features": "Contact"}, "complexity": "simple",
    }
    order_id = store.create_order(customer, payload, (10000, 20000))
    admin_email = f"paypal-admin-{uuid.uuid4().hex}@example.test"
    store.bootstrap_admin(admin_email, "a-very-strong-admin-password")
    admin_row = store.find_user(admin_email)
    admin = {k: admin_row[k] for k in ("id", "tenant_id", "email", "role")}
    assert store.update_status(admin, order_id, "reviewed") is True
    assert store.update_status(admin, order_id, "proposal") is True
    payment = store.create_payment_request(admin, order_id, 12500)
    assert payment["provider"] == "paypal"
    paypal_order_id = "5O" + uuid.uuid4().hex[:15].upper()
    valid_approval_url = "https://www.sandbox.paypal.com/checkoutnow?token=" + paypal_order_id
    for invalid_url in (
        "https://evil.example/checkoutnow?token=" + paypal_order_id,
        "https://www.sandbox.paypal.com:444/checkoutnow?token=" + paypal_order_id,
        "https://www.sandbox.paypal.com:bad/checkoutnow?token=" + paypal_order_id,
        "https://user@www.sandbox.paypal.com/checkoutnow?token=" + paypal_order_id,
    ):
        with pytest.raises(ValueError, match="invalid_paypal_order"):
            store.attach_paypal_order(payment["id"], paypal_order_id, invalid_url)
    store.attach_paypal_order(payment["id"], paypal_order_id, valid_approval_url)

    owned = store.get_paypal_capture_request(customer, order_id, paypal_order_id)
    assert owned is not None
    assert owned["id"] == uuid.UUID(payment["id"])
    assert int(owned["amount_minor"]) == 12500
    assert owned["status"] == "pending"
    other_customer = _customer(store)
    assert store.get_paypal_capture_request(other_customer, order_id, paypal_order_id) is None

    event = {
        "event_id": "WH-" + uuid.uuid4().hex,
        "capture_id": "3C679366HH908993F",
        "paypal_order_id": paypal_order_id,
        "amount_minor": 12500,
        "currency": "PLN",
    }
    first = store.complete_paypal_capture(event)
    second = store.complete_paypal_capture(event)
    assert first["recorded"] is True
    assert second["duplicate"] is True
    different_capture = {**event, "capture_id": "4D679366HH908993F"}
    with pytest.raises(ValueError, match="payment_already_settled_with_different_capture"):
        store.complete_paypal_capture(different_capture)
    assert store.list_orders(customer)[0]["status"] == "won"
    assert store.list_orders(customer)[0]["payment"]["provider"] == "paypal"
    with store.connect() as db:
        ledger = db.execute(
            "SELECT COUNT(*) AS count FROM cloud_finance_ledger WHERE payment_request_id=%s",
            (uuid.UUID(payment["id"]),),
        ).fetchone()
        events = db.execute(
            "SELECT COUNT(*) AS count FROM cloud_payment_events WHERE payment_request_id=%s",
            (uuid.UUID(payment["id"]),),
        ).fetchone()
    assert ledger["count"] == 1
    assert events["count"] == 1


def test_postgres_paypal_capture_rejects_mismatched_amount(store):
    customer = _customer(store)
    payload = {
        "name": "Mismatch", "service": "website", "detail": "landing",
        "style": "modern", "description": "", "requirements": {"pages": "Start", "features": "Form"},
        "complexity": "simple",
    }
    order_id = store.create_order(customer, payload, (10000, 20000))
    admin_email = f"paypal-mismatch-{uuid.uuid4().hex}@example.test"
    store.bootstrap_admin(admin_email, "a-very-strong-admin-password")
    row = store.find_user(admin_email)
    admin = {k: row[k] for k in ("id", "tenant_id", "email", "role")}
    store.update_status(admin, order_id, "reviewed")
    store.update_status(admin, order_id, "proposal")
    payment = store.create_payment_request(admin, order_id, 12500)
    paypal_order_id = "5O" + uuid.uuid4().hex[:15].upper()
    store.attach_paypal_order(payment["id"], paypal_order_id,
                              "https://www.sandbox.paypal.com/checkoutnow?token=" + paypal_order_id)
    with pytest.raises(ValueError, match="payment_details_mismatch"):
        store.complete_paypal_capture({
            "event_id": "WH-" + uuid.uuid4().hex,
            "capture_id": "3C679366HH908993F",
            "paypal_order_id": paypal_order_id,
            "payment_request_id": payment["id"],
            "amount_minor": 12499,
            "currency": "PLN",
        })

def test_postgres_order_status_transitions_are_guarded_and_idempotent(store):
    customer = _customer(store)
    payload = {
        "name": "Status Transition Customer", "service": "website", "detail": "landing",
        "style": "modern", "description": "Guarded status transition test",
        "requirements": {"pages": "Start", "features": "Contact"}, "complexity": "simple",
    }
    order_id = store.create_order(customer, payload, (10000, 20000))
    admin_email = f"status-admin-{uuid.uuid4().hex}@example.test"
    store.bootstrap_admin(admin_email, "a-very-strong-admin-password")
    admin_row = store.find_user(admin_email)
    admin = {key: admin_row[key] for key in ("id", "tenant_id", "email", "role")}

    with pytest.raises(ValueError, match="invalid_status"):
        store.update_status(admin, order_id, ["won"])
    with pytest.raises(ValueError, match="invalid_status_transition"):
        store.update_status(admin, order_id, "won")
    assert store.list_orders(customer)[0]["status"] == "new"

    assert store.update_status(admin, order_id, "reviewed") is True
    assert store.update_status(admin, order_id, "reviewed") is True
    assert store.update_status(admin, order_id, "proposal") is True
    assert store.update_status(admin, order_id, "lost") is True
    with pytest.raises(ValueError, match="invalid_status_transition"):
        store.update_status(admin, order_id, "won")
    assert store.list_orders(customer)[0]["status"] == "lost"




def test_postgres_paypal_capture_lookup_isolated_between_customer_tenants(store):
    first = _customer(store)
    second = _customer(store)
    payload = {
        "name": "Tenant isolation", "service": "website", "detail": "landing",
        "style": "modern", "description": "synthetic cross-tenant test",
        "requirements": {"pages": "Start", "features": "Form"}, "complexity": "simple",
    }
    order_id = store.create_order(first, payload, (10000, 20000))
    admin_email = f"tenant-payment-admin-{uuid.uuid4().hex}@example.test"
    store.bootstrap_admin(admin_email, "a-very-strong-admin-password")
    admin_row = store.find_user(admin_email)
    admin = {key: admin_row[key] for key in ("id", "tenant_id", "email", "role")}

    assert store.update_status(admin, order_id, "reviewed") is True
    assert store.update_status(admin, order_id, "proposal") is True
    payment = store.create_payment_request(admin, order_id, 12500)
    paypal_order_id = "5O190127TN364715A"
    store.attach_paypal_order(
        payment["id"], paypal_order_id,
        "https://www.sandbox.paypal.com/checkoutnow?token=" + paypal_order_id,
    )

    assert store.get_paypal_capture_request(first, order_id, paypal_order_id) is not None
    assert store.get_paypal_capture_request(second, order_id, paypal_order_id) is None
    assert [str(row["id"]) for row in store.list_orders(second)] == []



def test_postgres_messages_are_scoped_to_order_owner_and_tenant(store):
    first = _customer(store)
    second = _customer(store)
    payload = {
        "name": "Private thread", "service": "website", "detail": "landing",
        "style": "modern", "description": "synthetic message isolation test",
        "requirements": {"pages": "Start", "features": "Form"}, "complexity": "simple",
    }
    order_id = store.create_order(first, payload, (10000, 20000))
    assert store.list_messages(first, order_id) == []
    assert store.list_messages(second, order_id) is None
    customer_message = store.create_message(first, order_id, "  Proszę o doprecyzowanie zakresu.  ")
    assert customer_message["body"] == "Proszę o doprecyzowanie zakresu."

    admin_email = f"tenant-message-admin-{uuid.uuid4().hex}@example.test"
    store.bootstrap_admin(admin_email, "a-very-strong-admin-password")
    admin_row = store.find_user(admin_email)
    admin = {key: admin_row[key] for key in ("id", "tenant_id", "email", "role")}
    store.create_message(admin, order_id, "Wrócimy z odpowiedzią po analizie.")

    assert len(store.list_messages(first, order_id)) == 2
    assert store.list_messages(second, order_id) is None
    with pytest.raises(LookupError, match="order_not_found"):
        store.create_message(second, order_id, "Nieuprawniona wiadomość")
    for invalid in ("", "   ", "x" * 4001, "nul\x00byte", None):
        with pytest.raises(ValueError, match="invalid_message"):
            store.create_message(first, order_id, invalid)



def test_postgres_message_thread_has_bounded_lookup_index(store):
    with store.connect() as db:
        row = db.execute(
            "SELECT indexdef FROM pg_indexes WHERE schemaname=current_schema() "
            "AND tablename='cloud_messages' AND indexname='cloud_messages_thread_idx'"
        ).fetchone()
    assert row is not None
    assert "order_id" in row["indexdef"]
    assert "created_at" in row["indexdef"]
    assert "id" in row["indexdef"]


def test_postgres_message_thread_returns_newest_100_in_chronological_order(store):
    customer = _customer(store)
    payload = {
        "name": "Bounded thread", "service": "website", "detail": "landing",
        "style": "modern", "description": "synthetic bounded thread test",
        "requirements": {"pages": "Start"}, "complexity": "simple",
    }
    order_id = store.create_order(customer, payload, (10000, 20000))
    message_ids = []
    for index in range(105):
        message = store.create_message(customer, order_id, f"message-{index:03d}")
        message_ids.append(message["id"])

    # Pin deterministic timestamps so ordering does not depend on insert speed
    # or random UUID tie-breakers when the database clock has coarse precision.
    with store.connect() as db:
        for index, message_id in enumerate(message_ids):
            db.execute(
                "UPDATE cloud_messages SET created_at=now() + (%s * interval '1 second') WHERE id=%s",
                (index, message_id),
            )

    messages = store.list_messages(customer, order_id)
    bodies = [message["body"] for message in messages]
    assert len(bodies) == 100
    assert bodies[0] == "message-005"
    assert bodies[-1] == "message-104"
    assert bodies == [f"message-{index:03d}" for index in range(5, 105)]


def test_postgres_rate_limit_is_shared_between_cloud_store_instances(store):
    other_instance = CloudStore(store.url)
    subject = "synthetic-rate-limit-" + uuid.uuid4().hex
    assert store.allow_rate_limit("test_shared", subject, limit=1, window_seconds=60) is True
    assert other_instance.allow_rate_limit("test_shared", subject, limit=1, window_seconds=60) is False

    digest = hashlib.sha256(subject.encode("utf-8")).hexdigest()
    with store.connect() as db:
        row = db.execute(
            "SELECT subject_hash FROM cloud_rate_limits WHERE scope=%s AND subject_hash=%s",
            ("test_shared", digest),
        ).fetchone()
    assert row is not None
    assert subject not in row["subject_hash"]



def test_postgres_session_expiry_and_revocation_are_enforced(store):
    user = _customer(store)
    token = "S" * 43
    csrf = "C" * 43
    store.session_create(token, csrf, user["id"])

    row = store.session_get(token)
    assert row is not None
    assert str(row["id"]) == str(user["id"])
    assert row["csrf_hash"] == token_hash(csrf)

    with store.connect() as db:
        stored = db.execute(
            "SELECT token_hash FROM cloud_sessions WHERE token_hash=%s",
            (token_hash(token),),
        ).fetchone()
        assert stored is not None
        assert stored["token_hash"] != token
        db.execute(
            "UPDATE cloud_sessions SET expires_at=now()-interval '1 second' WHERE token_hash=%s",
            (token_hash(token),),
        )

    assert store.session_get(token) is None
    store.session_delete(token)
    with store.connect() as db:
        remaining = db.execute(
            "SELECT 1 FROM cloud_sessions WHERE token_hash=%s",
            (token_hash(token),),
        ).fetchone()
    assert remaining is None



def test_postgres_shared_rate_limit_resets_only_after_window_expiry(store):
    subject = "synthetic-window-" + uuid.uuid4().hex
    assert store.allow_rate_limit("test_window", subject, limit=1, window_seconds=60) is True
    assert store.allow_rate_limit("test_window", subject, limit=1, window_seconds=60) is False

    with store.connect() as db:
        db.execute(
            """UPDATE cloud_rate_limits
               SET window_started_at=now()-interval '61 seconds'
               WHERE scope=%s AND subject_hash=%s""",
            ("test_window", hashlib.sha256(subject.encode("utf-8")).hexdigest()),
        )

    assert store.allow_rate_limit("test_window", subject, limit=1, window_seconds=60) is True
    assert store.allow_rate_limit("test_window", subject, limit=1, window_seconds=60) is False
