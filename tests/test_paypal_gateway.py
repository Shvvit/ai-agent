from __future__ import annotations

import base64
import json
import pytest

from api.paypal_gateway import (
    PayPalGatewayError,
    PayPalWebhookVerificationError,
    PayPalEventError,
    create_order,
    settled_capture,
    verify_webhook_event,
)

REQUEST_ID = "12345678-1234-4234-8234-123456789012"
ORDER_ID = "87654321-4321-4321-8321-210987654321"
CLIENT_ID = "sandbox-client-id"
CLIENT_SECRET = "sandbox-client-secret"


class Response:
    def __init__(self, payload, url=None):
        self.payload = json.dumps(payload).encode()
        self.url = url

    def read(self, size):
        assert size == 65537
        return self.payload

    def geturl(self):
        return self.url or "https://api-m.sandbox.paypal.com"


def test_create_order_uses_sandbox_oauth_and_idempotency():
    captured = []
    def opener(request, timeout):
        assert timeout == 10
        captured.append(request)
        if request.full_url.endswith("/v1/oauth2/token"):
            assert request.data == b"grant_type=client_credentials"
            assert request.get_header("Authorization") == "Basic " + base64.b64encode(
                (CLIENT_ID + ":" + CLIENT_SECRET).encode()
            ).decode()
            return Response({"access_token": "a" * 32})
        body = json.loads(request.data)
        assert body["intent"] == "CAPTURE"
        assert body["purchase_units"][0]["amount"] == {"currency_code": "PLN", "value": "125.00"}
        assert body["purchase_units"][0]["custom_id"] == REQUEST_ID
        from api.paypal_gateway import _idempotency_key
        assert request.get_header("Paypal-request-id") == _idempotency_key("create", REQUEST_ID)
        return Response({"id": "5O190127TN364715T", "links": [
            {"rel": "payer-action", "href": "https://www.sandbox.paypal.com/checkoutnow?token=5O190127TN364715T"}
        ]})
    result = create_order(
        payment_request_id=REQUEST_ID, order_id=ORDER_ID, amount_minor=12500,
        currency="PLN", customer_email="client@example.test", product_name="Astra website",
        return_url="https://astra.example/panel/?payment=success",
        cancel_url="https://astra.example/panel/?payment=cancelled",
        client_id=CLIENT_ID, client_secret=CLIENT_SECRET, opener=opener,
    )
    assert result == {"id": "5O190127TN364715T",
                      "url": "https://www.sandbox.paypal.com/checkoutnow?token=5O190127TN364715T"}
    assert len(captured) == 2


def test_create_order_rejects_live_without_explicit_gate(monkeypatch):
    monkeypatch.delenv("ASTRA_PAYPAL_LIVE_ENABLED", raising=False)
    with pytest.raises(PayPalGatewayError):
        create_order(
            payment_request_id=REQUEST_ID, order_id=ORDER_ID, amount_minor=12500,
            currency="PLN", customer_email="client@example.test", product_name="Astra",
            return_url="https://astra.example/ok", cancel_url="https://astra.example/cancel",
            client_id=CLIENT_ID, client_secret=CLIENT_SECRET, environment="live",
            opener=lambda *args, **kwargs: pytest.fail("network must not be called"),
        )


@pytest.mark.parametrize("amount", [True, 0, 99, 100000001, 1.5])
def test_create_order_rejects_invalid_amounts(amount):
    with pytest.raises(PayPalGatewayError):
        create_order(
            payment_request_id=REQUEST_ID, order_id=ORDER_ID, amount_minor=amount,
            currency="PLN", customer_email="client@example.test", product_name="Astra",
            return_url="https://astra.example/ok", cancel_url="https://astra.example/cancel",
            client_id=CLIENT_ID, client_secret=CLIENT_SECRET,
            opener=lambda *args, **kwargs: pytest.fail("network must not be called"),
        )


def _event():
    return {
        "id": "WH-2WR32451HC0233532-67976317FL4543714",
        "event_type": "PAYMENT.CAPTURE.COMPLETED",
        "resource": {
            "id": "3C679366HH908993F",
            "status": "COMPLETED",
            "custom_id": REQUEST_ID,
            "amount": {"currency_code": "PLN", "value": "125.00"},
            "supplementary_data": {"related_ids": {"order_id": "5O190127TN364715T"}},
        },
    }


def test_settled_capture_accepts_only_completed_pln_capture():
    payment = settled_capture(_event())
    assert payment == {
        "event_id": "WH-2WR32451HC0233532-67976317FL4543714",
        "capture_id": "3C679366HH908993F",
        "paypal_order_id": "5O190127TN364715T",
        "payment_request_id": REQUEST_ID,
        "amount_minor": 12500,
        "currency": "PLN",
    }
    event = _event()
    event["event_type"] = "CHECKOUT.ORDER.APPROVED"
    assert settled_capture(event) is None

@pytest.mark.parametrize("mutate", [
    lambda resource: resource.update(custom_id="", invoice_id=""),
    lambda resource: resource.update(custom_id="not-a-uuid"),
    lambda resource: resource.update(invoice_id="aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"),
])
def test_settled_capture_rejects_invalid_payment_request_references(mutate):
    event = _event()
    mutate(event["resource"])
    with pytest.raises(PayPalEventError):
        settled_capture(event)


def test_settled_capture_accepts_invoice_id_when_custom_id_is_absent():
    event = _event()
    event["resource"].pop("custom_id")
    event["resource"]["invoice_id"] = REQUEST_ID
    assert settled_capture(event)["payment_request_id"] == REQUEST_ID


def test_settled_capture_preserves_order_id_correlation_when_reference_is_absent():
    event = _event()
    event["resource"].pop("custom_id")
    assert settled_capture(event)["payment_request_id"] is None


def test_settled_capture_rejects_conflicting_custom_and_invoice_references():
    event = _event()
    event["resource"]["invoice_id"] = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
    with pytest.raises(PayPalEventError):
        settled_capture(event)


@pytest.mark.parametrize("mutate", [
    lambda e: e["resource"]["amount"].update(value="125.001"),
    lambda e: e["resource"]["amount"].update(currency_code="EUR"),
    lambda e: e["resource"].update(custom_id="not-a-uuid"),
    lambda e: e["resource"].update(id="bad"),
    lambda e: e["resource"].update(status="PENDING"),
    lambda e: e["resource"]["supplementary_data"]["related_ids"].update(order_id="bad"),
])
def test_settled_capture_rejects_malformed_payment(mutate):
    event = _event()
    mutate(event)
    with pytest.raises(PayPalEventError):
        settled_capture(event)


def test_webhook_verification_calls_paypal_authoritative_endpoint():
    captured = []
    event = _event()
    headers = {
        "PAYPAL-TRANSMISSION-ID": "transmission-123",
        "PAYPAL-TRANSMISSION-TIME": "2026-12-26T20:00:00Z",
        "PAYPAL-TRANSMISSION-SIG": "signature",
        "PAYPAL-CERT-URL": "https://api-m.sandbox.paypal.com/v1/notifications/certs/CERT-123",
        "PAYPAL-AUTH-ALGO": "SHA256withRSA",
    }
    def opener(request, timeout):
        captured.append(request)
        if request.full_url.endswith("/v1/oauth2/token"):
            return Response({"access_token": "a" * 32})
        body = json.loads(request.data)
        assert body["webhook_event"] == event
        assert body["webhook_id"] == "webhook-id-123"
        return Response({"verification_status": "SUCCESS"})
    assert verify_webhook_event(
        event, headers, webhook_id="webhook-id-123",
        client_id=CLIENT_ID, client_secret=CLIENT_SECRET, opener=opener,
    )
    assert len(captured) == 2


def test_webhook_verification_rejects_invalid_status():
    event = _event()
    headers = {
        "PAYPAL-TRANSMISSION-ID": "transmission-123",
        "PAYPAL-TRANSMISSION-TIME": "2026-12-26T20:00:00Z",
        "PAYPAL-TRANSMISSION-SIG": "signature",
        "PAYPAL-CERT-URL": "https://api-m.sandbox.paypal.com/v1/notifications/certs/CERT-123",
        "PAYPAL-AUTH-ALGO": "SHA256withRSA",
    }
    def opener(request, timeout):
        if request.full_url.endswith("/v1/oauth2/token"):
            return Response({"access_token": "a" * 32})
        return Response({"verification_status": "FAILURE"})
    with pytest.raises(PayPalWebhookVerificationError):
        verify_webhook_event(
            event, headers, webhook_id="webhook-id-123",
            client_id=CLIENT_ID, client_secret=CLIENT_SECRET, opener=opener,
        )


def test_api_redirect_to_other_host_is_rejected():
    def opener(request, timeout):
        return Response({"access_token": "a" * 32}, "https://attacker.example/steal")
    from api.paypal_gateway import _api_request
    with pytest.raises(PayPalGatewayError):
        _api_request(
            "https://api-m.sandbox.paypal.com/v1/test", method="GET",
            headers={}, opener=opener,
        )


def test_cloud_paypal_webhook_records_only_verified_capture(monkeypatch):
    import io
    from api.cloud import CloudApp
    import api.paypal_gateway as gateway

    event = _event()
    raw = json.dumps(event).encode()
    received = {}
    class FakeStore:
        def complete_paypal_capture(self, payment):
            received["payment"] = payment

    monkeypatch.setenv("PAYPAL_CLIENT_ID", CLIENT_ID)
    monkeypatch.setenv("PAYPAL_CLIENT_SECRET", CLIENT_SECRET)
    monkeypatch.setenv("PAYPAL_WEBHOOK_ID", "webhook-id-123")
    monkeypatch.setattr(gateway, "verify_webhook_event", lambda event, headers: received.setdefault("verified_headers", headers) is not None)
    app = CloudApp(FakeStore(), allowed_origin=None, secure_cookie=False)
    status = {}
    def start(value, headers):
        status["value"] = value
    env = {
        "PATH_INFO": "/api/cloud/paypal/webhook",
        "REQUEST_METHOD": "POST",
        "CONTENT_LENGTH": str(len(raw)),
        "wsgi.input": io.BytesIO(raw),
        "HTTP_PAYPAL_TRANSMISSION_ID": "transmission-123",
        "HTTP_PAYPAL_TRANSMISSION_TIME": "2026-12-26T20:00:00Z",
        "HTTP_PAYPAL_TRANSMISSION_SIG": "signature",
        "HTTP_PAYPAL_CERT_URL": "https://api.sandbox.paypal.com/v1/notifications/certs/CERT-123",
        "HTTP_PAYPAL_AUTH_ALGO": "SHA256withRSA",
    }
    body = app(env, start)[0]
    assert status["value"].startswith("200")
    assert json.loads(body)["received"] is True
    assert received["payment"]["capture_id"] == "3C679366HH908993F"
    assert received["verified_headers"]["PAYPAL-TRANSMISSION-ID"] == "transmission-123"


def test_cloud_paypal_webhook_fails_closed_when_not_configured(monkeypatch):
    import io
    from api.cloud import CloudApp
    for key in ("PAYPAL_CLIENT_ID", "PAYPAL_CLIENT_SECRET", "PAYPAL_WEBHOOK_ID"):
        monkeypatch.delenv(key, raising=False)
    app = CloudApp(object(), allowed_origin=None, secure_cookie=False)
    status = {}
    def start(value, headers):
        status["value"] = value
    body = app({
        "PATH_INFO": "/api/cloud/paypal/webhook", "REQUEST_METHOD": "POST",
        "CONTENT_LENGTH": "2", "wsgi.input": io.BytesIO(b"{}"),
    }, start)[0]
    assert status["value"].startswith("503")
    assert json.loads(body)["error"] == "payments_not_configured"


def test_cloud_paypal_webhook_rejects_unverified_event(monkeypatch):
    import io
    from api.cloud import CloudApp
    import api.paypal_gateway as gateway
    monkeypatch.setenv("PAYPAL_CLIENT_ID", CLIENT_ID)
    monkeypatch.setenv("PAYPAL_CLIENT_SECRET", CLIENT_SECRET)
    monkeypatch.setenv("PAYPAL_WEBHOOK_ID", "webhook-id-123")
    def reject(event, headers):
        raise PayPalWebhookVerificationError("invalid signature")
    monkeypatch.setattr(gateway, "verify_webhook_event", reject)
    app = CloudApp(object(), allowed_origin=None, secure_cookie=False)
    raw = json.dumps(_event()).encode()
    status = {}
    def start(value, headers):
        status["value"] = value
    app({
        "PATH_INFO": "/api/cloud/paypal/webhook", "REQUEST_METHOD": "POST",
        "CONTENT_LENGTH": str(len(raw)), "wsgi.input": io.BytesIO(raw),
    }, start)
    assert status["value"].startswith("400")


def test_cloud_paypal_webhook_returns_retryable_status_for_provider_outage(monkeypatch):
    import io
    from api.cloud import CloudApp
    import api.paypal_gateway as gateway
    monkeypatch.setenv("PAYPAL_CLIENT_ID", CLIENT_ID)
    monkeypatch.setenv("PAYPAL_CLIENT_SECRET", CLIENT_SECRET)
    monkeypatch.setenv("PAYPAL_WEBHOOK_ID", "webhook-id-123")
    def unavailable(event, headers):
        raise PayPalGatewayError("temporary")
    monkeypatch.setattr(gateway, "verify_webhook_event", unavailable)
    app = CloudApp(object(), allowed_origin=None, secure_cookie=False)
    raw = json.dumps(_event()).encode()
    status = {}
    def start(value, headers):
        status["value"] = value
    app({
        "PATH_INFO": "/api/cloud/paypal/webhook", "REQUEST_METHOD": "POST",
        "CONTENT_LENGTH": str(len(raw)), "wsgi.input": io.BytesIO(raw),
    }, start)
    assert status["value"].startswith("503")


def test_capture_order_uses_stable_idempotency_and_validates_provider_amount():
    captured = []
    def opener(request, timeout):
        captured.append(request)
        if request.full_url.endswith("/v1/oauth2/token"):
            return Response({"access_token": "a" * 32})
        body = json.loads(request.data)
        assert body == {}
        from api.paypal_gateway import _idempotency_key
        assert request.get_header("Paypal-request-id") == _idempotency_key("capture", REQUEST_ID)
        return Response({
            "id": "5O190127TN364715T",
            "status": "COMPLETED",
            "purchase_units": [{
                "custom_id": REQUEST_ID,
                "reference_id": ORDER_ID,
                "payments": {"captures": [{
                    "id": "3C679366HH908993F",
                    "status": "COMPLETED",
                    "amount": {"currency_code": "PLN", "value": "125.00"},
                }]}
            }],
        })
    from api.paypal_gateway import capture_order
    result = capture_order(
        paypal_order_id="5O190127TN364715T",
        payment_request_id=REQUEST_ID,
        order_id=ORDER_ID,
        amount_minor=12500,
        currency="PLN",
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        opener=opener,
    )
    assert result == {
        "id": "3C679366HH908993F",
        "order_id": "5O190127TN364715T",
        "status": "COMPLETED",
        "amount_minor": 12500,
        "currency": "PLN",
    }
    assert len(captured) == 2


def test_capture_order_rejects_mismatched_amount():
    def opener(request, timeout):
        if request.full_url.endswith("/v1/oauth2/token"):
            return Response({"access_token": "a" * 32})
        return Response({
            "id": "5O190127TN364715T",
            "status": "COMPLETED",
            "purchase_units": [{
                "payments": {"captures": [{
                    "id": "3C679366HH908993F",
                    "status": "COMPLETED",
                    "amount": {"currency_code": "PLN", "value": "124.99"},
                }]}
            }],
        })
    from api.paypal_gateway import capture_order
    with pytest.raises(PayPalGatewayError):
        capture_order(
            paypal_order_id="5O190127TN364715T",
            payment_request_id=REQUEST_ID,
            order_id=ORDER_ID,
            amount_minor=12500,
            currency="PLN",
            client_id=CLIENT_ID,
            client_secret=CLIENT_SECRET,
            opener=opener,
        )


def test_cloud_paypal_capture_is_bound_to_authenticated_order(monkeypatch):
    import io
    from api.cloud import CloudApp, token_hash
    import api.paypal_gateway as gateway

    captured = {}
    class FakeStore:
        def session_get(self, token):
            return {"id": "customer-id", "tenant_id": "tenant-id",
                    "email": "customer@example.test", "role": "customer",
                    "csrf_hash": token_hash("b" * 43)}
        def get_paypal_capture_request(self, user, order_id, paypal_order_id):
            captured["lookup"] = (user["role"], order_id, paypal_order_id)
            return {"id": REQUEST_ID, "order_id": ORDER_ID, "amount_minor": 12500,
                    "currency": "PLN", "paypal_order_id": paypal_order_id, "status": "pending"}
    def fake_capture(**kwargs):
        captured["capture"] = kwargs
        return {"id": "3C679366HH908993F", "order_id": "5O190127TN364715T",
                "status": "COMPLETED", "amount_minor": 12500, "currency": "PLN"}
    monkeypatch.setattr(gateway, "capture_order", fake_capture)
    app = CloudApp(FakeStore(), allowed_origin=None, secure_cookie=True)
    raw = json.dumps({"paypal_order_id": "5O190127TN364715T"}).encode()
    status = {}
    def start(value, headers):
        status["value"] = value
    body = app({
        "PATH_INFO": f"/api/cloud/orders/{ORDER_ID}/capture",
        "REQUEST_METHOD": "POST",
        "CONTENT_LENGTH": str(len(raw)),
        "CONTENT_TYPE": "application/json",
        "HTTP_COOKIE": "astra_session=" + "a" * 43,
        "HTTP_X_CSRF_TOKEN": "b" * 43,
        "wsgi.input": io.BytesIO(raw),
    }, start)[0]
    assert status["value"].startswith("200")
    assert json.loads(body)["status"] == "COMPLETED"
    assert captured["lookup"] == ("customer", ORDER_ID, "5O190127TN364715T")
    assert captured["capture"]["amount_minor"] == 12500
    assert captured["capture"]["payment_request_id"] == REQUEST_ID


def test_cloud_paypal_capture_does_not_allow_unowned_order(monkeypatch):
    import io
    from api.cloud import CloudApp, token_hash
    import api.paypal_gateway as gateway

    class FakeStore:
        def session_get(self, token):
            return {"id": "customer-id", "tenant_id": "tenant-id",
                    "email": "customer@example.test", "role": "customer",
                    "csrf_hash": token_hash("b" * 43)}
        def get_paypal_capture_request(self, user, order_id, paypal_order_id):
            return None
    monkeypatch.setattr(gateway, "capture_order", lambda **kwargs: pytest.fail("capture must not run"))
    app = CloudApp(FakeStore(), allowed_origin=None, secure_cookie=True)
    raw = json.dumps({"paypal_order_id": "5O190127TN364715T"}).encode()
    status = {}
    def start(value, headers):
        status["value"] = value
    body = app({
        "PATH_INFO": f"/api/cloud/orders/{ORDER_ID}/capture",
        "REQUEST_METHOD": "POST",
        "CONTENT_LENGTH": str(len(raw)),
        "CONTENT_TYPE": "application/json",
        "HTTP_COOKIE": "astra_session=" + "a" * 43,
        "HTTP_X_CSRF_TOKEN": "b" * 43,
        "wsgi.input": io.BytesIO(raw),
    }, start)[0]
    assert status["value"].startswith("404")
    assert json.loads(body)["error"] == "payment_not_found"



@pytest.mark.parametrize("value", ["125", "125.0", "1.25e2", "125.001", "NaN", "Infinity"])
def test_settled_capture_requires_exact_two_decimal_amount(value):
    event = _event()
    event["resource"]["amount"]["value"] = value
    from api.paypal_gateway import PayPalEventError
    with pytest.raises(PayPalEventError):
        settled_capture(event)



def test_settled_capture_can_be_correlated_without_optional_custom_id():
    event = _event()
    event["resource"].pop("custom_id")
    payment = settled_capture(event)
    assert payment["payment_request_id"] is None
    assert payment["paypal_order_id"] == "5O190127TN364715T"


@pytest.mark.parametrize("bad_url", [
    "http://astra.example/success", "https://localhost/success",
    "https://localhost.localdomain/success", "https://127.0.0.1/success",
    "https://10.0.0.8/success", "https://169.254.169.254/success",
    "https://[::1]/success", "https://astra.example:8443/success",
    "https://user@astra.example/success", "https://astra.example../success",
    "https://bad_label.astra.example/success", "https://astra.example.123/success",
    "https://astra.example/success#fragment",
])
def test_create_order_rejects_untrusted_return_urls_before_network(bad_url):
    with pytest.raises(PayPalGatewayError):
        create_order(
            payment_request_id=REQUEST_ID, order_id=ORDER_ID, amount_minor=12500,
            currency="PLN", customer_email="client@example.test", product_name="Astra",
            return_url=bad_url, cancel_url="https://astra.example/cancel",
            client_id=CLIENT_ID, client_secret=CLIENT_SECRET,
            opener=lambda *args, **kwargs: pytest.fail("network must not be called"),
        )


def test_paypal_api_rejects_untrusted_final_response_url():
    class RedirectedResponse(Response):
        def geturl(self):
            return "https://api-m.sandbox.paypal.com:8443/v1/oauth2/token"
    def opener(request, timeout):
        return RedirectedResponse({"access_token": "a" * 32})
    with pytest.raises(PayPalGatewayError, match="unexpected destination"):
        create_order(
            payment_request_id=REQUEST_ID, order_id=ORDER_ID, amount_minor=12500,
            currency="PLN", customer_email="client@example.test", product_name="Astra",
            return_url="https://astra.example/success", cancel_url="https://astra.example/cancel",
            client_id=CLIENT_ID, client_secret=CLIENT_SECRET, opener=opener,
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
def test_create_order_rejects_untrusted_return_urls_before_network(bad_url):
    with pytest.raises(PayPalGatewayError):
        create_order(
            payment_request_id=REQUEST_ID, order_id=ORDER_ID, amount_minor=12500,
            currency="PLN", customer_email="client@example.test", product_name="Astra",
            return_url=bad_url, cancel_url="https://astra.example/cancel",
            client_id=CLIENT_ID, client_secret=CLIENT_SECRET,
            opener=lambda *args, **kwargs: pytest.fail("network must not be called"),
        )


def test_paypal_rejects_malformed_provider_approval_url():
    calls = 0
    def opener(request, timeout):
        nonlocal calls
        calls += 1
        if calls == 1:
            return Response({"access_token": "a" * 32})
        return Response({
            "id": "5O190127TN364715T",
            "links": [{"rel": "payer-action", "href": "https://[malformed/checkoutnow"}],
        })
    with pytest.raises(PayPalGatewayError, match="invalid approval link"):
        create_order(
            payment_request_id=REQUEST_ID, order_id=ORDER_ID, amount_minor=12500,
            currency="PLN", customer_email="client@example.test", product_name="Astra",
            return_url="https://astra.example/success", cancel_url="https://astra.example/cancel",
            client_id=CLIENT_ID, client_secret=CLIENT_SECRET, opener=opener,
        )



def test_paypal_environment_credentials_reject_control_characters(monkeypatch):
    monkeypatch.setenv("PAYPAL_CLIENT_ID", "sandbox-client-id\nforged")
    monkeypatch.setenv("PAYPAL_CLIENT_SECRET", CLIENT_SECRET)
    with pytest.raises(PayPalGatewayError, match="not configured"):
        create_order(
            payment_request_id=REQUEST_ID, order_id=ORDER_ID, amount_minor=12500,
            currency="PLN", customer_email="client@example.test", product_name="Astra",
            return_url="https://astra.example/ok", cancel_url="https://astra.example/cancel",
            opener=lambda *args, **kwargs: pytest.fail("invalid credentials must not reach network"),
        )


def test_paypal_environment_webhook_id_rejects_control_characters(monkeypatch):
    from api.paypal_gateway import verify_webhook_event

    monkeypatch.setenv("PAYPAL_WEBHOOK_ID", "webhook-id\nforged")
    with pytest.raises(PayPalWebhookVerificationError, match="not configured"):
        verify_webhook_event({"id": "evt", "event_type": "PAYMENT.CAPTURE.COMPLETED"}, {})
