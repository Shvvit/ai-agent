from __future__ import annotations

import base64
import json
from urllib.parse import urlsplit

import pytest

from api.paypal_gateway import (
    PayPalGatewayError,
    PayPalWebhookVerificationError,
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
        assert request.get_header("Paypal-request-id") == "astra-payment-" + REQUEST_ID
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
    lambda e: e["resource"]["amount"].update(value="125.001"),
    lambda e: e["resource"]["amount"].update(currency_code="EUR"),
    lambda e: e["resource"].update(custom_id="not-a-uuid"),
    lambda e: e["resource"].update(id="bad"),
    lambda e: e["resource"]["supplementary_data"]["related_ids"].update(order_id="bad"),
])
def test_settled_capture_rejects_malformed_payment(mutate):
    event = _event()
    mutate(event)
    with pytest.raises(PayPalGatewayError):
        settled_capture(event)


def test_webhook_verification_calls_paypal_authoritative_endpoint():
    captured = []
    event = _event()
    headers = {
        "PAYPAL-TRANSMISSION-ID": "transmission-123",
        "PAYPAL-TRANSMISSION-TIME": "2026-12-26T20:00:00Z",
        "PAYPAL-TRANSMISSION-SIG": "signature",
        "PAYPAL-CERT-URL": "https://api-m.sandbox.paypal.com/cert.pem",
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
        "PAYPAL-CERT-URL": "https://api-m.sandbox.paypal.com/cert.pem",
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
