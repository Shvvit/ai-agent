from __future__ import annotations

import hashlib
import hmac
import io
import json
import time
from urllib.parse import parse_qs

import pytest

from api.stripe_gateway import (
    StripeGatewayError,
    create_checkout_session,
    settled_checkout,
    verify_webhook_signature,
)


REQUEST_ID = "12345678-1234-4234-8234-123456789012"
ORDER_ID = "87654321-4321-4321-8321-210987654321"
WEBHOOK_SECRET = "whsec_test_secret_for_unit_tests"


def _event():
    return {
        "id": "evt_test_123",
        "type": "checkout.session.completed",
        "data": {"object": {
            "object": "checkout.session",
            "id": "cs_test_123",
            "mode": "payment",
            "payment_status": "paid",
            "payment_intent": "pi_test_123",
            "amount_total": 12500,
            "currency": "pln",
            "metadata": {"payment_request_id": REQUEST_ID, "order_id": ORDER_ID},
        }},
    }


def _signed(event, timestamp=None):
    timestamp = int(time.time()) if timestamp is None else timestamp
    payload = json.dumps(event, separators=(",", ":")).encode()
    signed = str(timestamp).encode() + b"." + payload
    digest = hmac.new(WEBHOOK_SECRET.encode(), signed, hashlib.sha256).hexdigest()
    return payload, f"t={timestamp},v1={digest}"


def test_stripe_checkout_uses_test_key_and_idempotency(monkeypatch):
    captured = {}
    class Response:
        def read(self, size):
            assert size == 65537
            return b'{"id":"cs_test_123","url":"https://checkout.stripe.com/c/pay/cs_test_123"}'
    def opener(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = dict(request.header_items())
        captured["form"] = parse_qs(request.data.decode())
        captured["timeout"] = timeout
        return Response()
    result = create_checkout_session(
        payment_request_id=REQUEST_ID, order_id=ORDER_ID, amount_minor=12500,
        currency="PLN", customer_email="client@example.test", product_name="Astra website",
        success_url="https://astra.example/panel/?payment=success",
        cancel_url="https://astra.example/panel/?payment=cancelled",
        secret_key="sk_test_unit_test_key", opener=opener,
    )
    assert result["id"] == "cs_test_123"
    assert captured["url"] == "https://api.stripe.com/v1/checkout/sessions"
    assert captured["timeout"] == 10
    assert captured["form"]["line_items[0][price_data][unit_amount]"] == ["12500"]
    assert captured["form"]["metadata[order_id]"] == [ORDER_ID]
    assert captured["headers"]["Idempotency-key"] == "astra-payment-" + REQUEST_ID


@pytest.mark.parametrize("checkout_url", [
    "https://checkout.stripe.com:444/c/pay/cs_test_123",
    "https://user@checkout.stripe.com/c/pay/cs_test_123",
    "https://checkout.stripe.com:bad/c/pay/cs_test_123",
    "http://checkout.stripe.com/c/pay/cs_test_123",
    "https://evil.example/c/pay/cs_test_123",
])
def test_stripe_checkout_rejects_untrusted_provider_return_urls(checkout_url):
    class Response:
        def read(self, size):
            return json.dumps({"id": "cs_test_123", "url": checkout_url}).encode()
    with pytest.raises(StripeGatewayError, match="invalid checkout session"):
        create_checkout_session(
            payment_request_id=REQUEST_ID, order_id=ORDER_ID, amount_minor=12500,
            currency="PLN", customer_email="client@example.test", product_name="Astra",
            success_url="https://astra.example/success", cancel_url="https://astra.example/cancel",
            secret_key="sk_test_unit_test_key", opener=lambda *args, **kwargs: Response(),
        )


def test_stripe_live_mode_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("ASTRA_STRIPE_LIVE_ENABLED", raising=False)
    with pytest.raises(StripeGatewayError):
        create_checkout_session(
            payment_request_id=REQUEST_ID, order_id=ORDER_ID, amount_minor=12500,
            currency="PLN", customer_email="client@example.test", product_name="Astra",
            success_url="https://astra.example/success", cancel_url="https://astra.example/cancel",
            secret_key="sk_live_never_enable_in_tests",
        )


@pytest.mark.parametrize("amount", [True, 0, 99, 100000001, 1.5])
def test_stripe_checkout_rejects_invalid_amounts(amount):
    with pytest.raises(StripeGatewayError):
        create_checkout_session(
            payment_request_id=REQUEST_ID, order_id=ORDER_ID, amount_minor=amount,
            currency="PLN", customer_email="client@example.test", product_name="Astra",
            success_url="https://astra.example/success", cancel_url="https://astra.example/cancel",
            secret_key="sk_test_unit_test_key",
        )


def test_stripe_webhook_signature_verifies_and_rejects_replay():
    payload, signature = _signed(_event(), timestamp=1_800_000_000)
    event = verify_webhook_signature(payload, signature, WEBHOOK_SECRET, now=1_800_000_000)
    assert event["id"] == "evt_test_123"
    with pytest.raises(StripeGatewayError):
        verify_webhook_signature(payload, signature, WEBHOOK_SECRET, now=1_800_001_000)
    with pytest.raises(StripeGatewayError):
        verify_webhook_signature(payload, signature + "0", WEBHOOK_SECRET, now=1_800_000_000)


def test_settled_checkout_accepts_only_paid_pln_checkout_sessions():
    event = _event()
    payment = settled_checkout(event)
    assert payment == {
        "event_id": "evt_test_123", "session_id": "cs_test_123",
        "payment_intent_id": "pi_test_123", "payment_request_id": REQUEST_ID,
        "order_id": ORDER_ID, "amount_minor": 12500, "currency": "PLN",
    }
    event["data"]["object"]["payment_status"] = "unpaid"
    assert settled_checkout(event) is None
    event["data"]["object"]["payment_status"] = "paid"
    event["data"]["object"]["currency"] = "eur"
    with pytest.raises(StripeGatewayError):
        settled_checkout(event)


def test_cloud_stripe_webhook_records_only_verified_event(monkeypatch):
    from api.cloud import CloudApp
    payload, signature = _signed(_event())
    class FakeStore:
        received = None
        def complete_stripe_checkout(self, payment):
            self.received = payment
    store = FakeStore()
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", WEBHOOK_SECRET)
    app = CloudApp(store, allowed_origin=None, secure_cookie=False)
    status = {}
    def start(value, headers):
        status["value"] = value
    env = {
        "PATH_INFO": "/api/cloud/stripe/webhook", "REQUEST_METHOD": "POST",
        "CONTENT_LENGTH": str(len(payload)), "HTTP_STRIPE_SIGNATURE": signature,
        "wsgi.input": io.BytesIO(payload),
    }
    body = app(env, start)[0]
    assert status["value"].startswith("200")
    assert json.loads(body)["received"] is True
    assert store.received["payment_intent_id"] == "pi_test_123"


def test_cloud_stripe_webhook_rejects_invalid_signature(monkeypatch):
    from api.cloud import CloudApp
    payload, signature = _signed(_event())
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", WEBHOOK_SECRET)
    app = CloudApp(object(), allowed_origin=None, secure_cookie=False)
    status = {}
    def start(value, headers):
        status["value"] = value
    env = {
        "PATH_INFO": "/api/cloud/stripe/webhook", "REQUEST_METHOD": "POST",
        "CONTENT_LENGTH": str(len(payload)), "HTTP_STRIPE_SIGNATURE": signature.rsplit("v1=", 1)[0] + "v1=bad",
        "wsgi.input": io.BytesIO(payload),
    }
    app(env, start)
    assert status["value"].startswith("400")


def test_cloud_checkout_endpoint_requires_admin_csrf_and_https(monkeypatch):
    from api.cloud import CloudApp, token_hash
    import api.paypal_gateway as gateway
    order_id = ORDER_ID
    payment_request_id = REQUEST_ID
    class FakeStore:
        attached = None
        def session_get(self, token):
            return {"id": "admin-id", "tenant_id": "tenant-id", "email": "admin@example.test",
                    "role": "admin", "csrf_hash": token_hash("b" * 43)}
        def create_payment_request(self, user, oid, amount):
            assert oid == order_id and amount == 12500
            return {"id": payment_request_id, "order_id": order_id, "amount_minor": amount,
                    "email": "client@example.test", "service": "website"}
        def attach_paypal_order(self, pid, order_ref, url):
            self.attached = (pid, order_ref, url)
    store = FakeStore()
    monkeypatch.setenv("ASTRA_PUBLIC_BASE_URL", "https://astra.example")
    monkeypatch.setattr(gateway, "create_order", lambda **kwargs: {
        "id": "5O190127TN364715T",
        "url": "https://www.sandbox.paypal.com/checkoutnow?token=5O190127TN364715T"
    })
    app = CloudApp(store, allowed_origin=None, secure_cookie=True)
    raw = json.dumps({"amount_minor": 12500}).encode()
    status = {}
    def start(value, headers):
        status["value"] = value
    env = {
        "PATH_INFO": f"/api/cloud/orders/{order_id}/checkout", "REQUEST_METHOD": "POST",
        "CONTENT_LENGTH": str(len(raw)), "CONTENT_TYPE": "application/json",
        "HTTP_COOKIE": "astra_session=" + "a" * 43, "HTTP_X_CSRF_TOKEN": "b" * 43,
        "wsgi.input": io.BytesIO(raw),
    }
    body = app(env, start)[0]
    result = json.loads(body)
    assert status["value"].startswith("201")
    assert result["checkout_url"].startswith("https://www.sandbox.paypal.com/")
    assert result["provider"] == "paypal"
    assert store.attached[0] == payment_request_id


@pytest.mark.parametrize("bad_url", [
    "http://astra.example/success", "https://localhost/success",
    "https://localhost.localdomain/success", "https://127.0.0.1/success",
    "https://10.0.0.8/success", "https://169.254.169.254/success",
    "https://[::1]/success", "https://astra.example:8443/success",
    "https://user@astra.example/success", "https://astra.example../success",
    "https://bad_label.astra.example/success", "https://astra.example.123/success",
    "https://astra.example/success#fragment",
])
def test_stripe_checkout_rejects_untrusted_return_urls_before_network(bad_url):
    with pytest.raises(StripeGatewayError):
        create_checkout_session(
            payment_request_id=REQUEST_ID, order_id=ORDER_ID, amount_minor=12500,
            currency="PLN", customer_email="client@example.test", product_name="Astra",
            success_url=bad_url, cancel_url="https://astra.example/cancel",
            secret_key="sk_test_unit_test_key",
            opener=lambda *args, **kwargs: pytest.fail("network must not be called"),
        )


def test_stripe_checkout_rejects_untrusted_final_response_url():
    class RedirectedResponse:
        def read(self, size):
            return b'{"id":"cs_test_123","url":"https://checkout.stripe.com/c/pay/cs_test_123"}'
        def geturl(self):
            return "https://attacker.example/collect"
    with pytest.raises(StripeGatewayError, match="unexpected destination"):
        create_checkout_session(
            payment_request_id=REQUEST_ID, order_id=ORDER_ID, amount_minor=12500,
            currency="PLN", customer_email="client@example.test", product_name="Astra",
            success_url="https://astra.example/success", cancel_url="https://astra.example/cancel",
            secret_key="sk_test_unit_test_key",
            opener=lambda *args, **kwargs: RedirectedResponse(),
        )


@pytest.mark.parametrize("bad_url", [
    "http://astra.example/success", "https://localhost/success",
    "https://localhost.localdomain/success", "https://127.0.0.1/success",
    "https://10.0.0.8/success", "https://169.254.169.254/success",
    "https://[::1]/success", "https://astra.example:8443/success",
    "https://user@astra.example/success", "https://astra.example../success",
    "https://bad_label.astra.example/success", "https://astra.example.123/success",
    "https://astra.example/success#fragment",
])
def test_stripe_checkout_rejects_untrusted_return_urls_before_network(bad_url):
    with pytest.raises(StripeGatewayError):
        create_checkout_session(
            payment_request_id=REQUEST_ID, order_id=ORDER_ID, amount_minor=12500,
            currency="PLN", customer_email="client@example.test", product_name="Astra",
            success_url=bad_url, cancel_url="https://astra.example/cancel",
            secret_key="sk_test_unit_test_key",
            opener=lambda *args, **kwargs: pytest.fail("network must not be called"),
        )



def test_stripe_environment_secret_rejects_control_characters(monkeypatch):
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_valid\nforged")
    with pytest.raises(StripeGatewayError, match="not configured"):
        create_checkout_session(
            payment_request_id=REQUEST_ID, order_id=ORDER_ID, amount_minor=12500,
            currency="PLN", customer_email="client@example.test", product_name="Astra",
            success_url="https://astra.example/ok", cancel_url="https://astra.example/cancel",
            opener=lambda *args, **kwargs: pytest.fail("invalid credentials must not reach network"),
        )
