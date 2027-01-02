from __future__ import annotations

import base64
import json
import os
import re
import uuid
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from security.public_url import is_public_https_url
from security.secrets import EnvironmentSecretProvider


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _idempotency_key(action: str, payment_request_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "astra-paypal:" + action + ":" + payment_request_id))


class PayPalGatewayError(RuntimeError):
    """Safe, non-sensitive failure from the PayPal API."""


class PayPalWebhookVerificationError(PayPalGatewayError):
    """PayPal rejected the webhook transmission."""


class PayPalEventError(ValueError):
    """A verified PayPal event does not describe a valid Astra payment capture."""


def _configuration(*, client_id=None, client_secret=None, environment=None):
    provider = EnvironmentSecretProvider()
    try:
        client_id = (provider.get("PAYPAL_CLIENT_ID") or "") if client_id is None else client_id
        client_secret = (provider.get("PAYPAL_CLIENT_SECRET") or "") if client_secret is None else client_secret
    except ValueError:
        raise PayPalGatewayError("PayPal is not configured.") from None
    environment = os.environ.get("PAYPAL_ENVIRONMENT", "sandbox") if environment is None else environment
    if not isinstance(client_id, str) or not 8 <= len(client_id) <= 256 or any(c.isspace() for c in client_id):
        raise PayPalGatewayError("PayPal is not configured.")
    if not isinstance(client_secret, str) or not 8 <= len(client_secret) <= 256 or any(c.isspace() for c in client_secret):
        raise PayPalGatewayError("PayPal is not configured.")
    if environment not in {"sandbox", "live"}:
        raise PayPalGatewayError("Invalid PayPal environment.")
    if environment == "live" and os.environ.get("ASTRA_PAYPAL_LIVE_ENABLED", "").lower() != "true":
        raise PayPalGatewayError("PayPal live payments are disabled until separately authorized.")
    api_host = "api-m.sandbox.paypal.com" if environment == "sandbox" else "api-m.paypal.com"
    checkout_host = "www.sandbox.paypal.com" if environment == "sandbox" else "www.paypal.com"
    return client_id, client_secret, environment, "https://" + api_host, checkout_host


def _read_json(response):
    raw = response.read(65537)
    if not isinstance(raw, bytes) or len(raw) > 65536:
        raise PayPalGatewayError("PayPal response exceeded the size limit.")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PayPalGatewayError("PayPal returned an invalid response.") from exc
    if not isinstance(payload, dict):
        raise PayPalGatewayError("PayPal returned an invalid response.")
    return payload


def _api_request(url, *, method, headers, body=None, opener=None):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise PayPalGatewayError("Invalid PayPal API destination.")
    request = Request(url, data=body, headers=headers, method=method)
    try:
        response = (opener(request, timeout=10) if opener is not None
                    else build_opener(_NoRedirect()).open(request, timeout=10))
        final_url = getattr(response, "geturl", lambda: url)()
        try:
            final = urlsplit(final_url) if isinstance(final_url, str) else None
            final_port = final.port if final is not None else None
        except ValueError:
            raise PayPalGatewayError("PayPal API redirected to an unexpected destination.") from None
        if (final is None or final.scheme != "https" or final.hostname != parsed.hostname
                or final.username is not None or final.password is not None
                or final_port not in (None, 443) or final.fragment):
            raise PayPalGatewayError("PayPal API redirected to an unexpected destination.")
        return _read_json(response)
    except HTTPError as exc:
        raise PayPalGatewayError("PayPal rejected the API request.") from exc
    except (URLError, TimeoutError, OSError, UnicodeDecodeError) as exc:
        raise PayPalGatewayError("PayPal is temporarily unavailable.") from exc


def _access_token(config, *, opener=None):
    client_id, client_secret, _, api_base, _ = config
    credentials = base64.b64encode((client_id + ":" + client_secret).encode("utf-8")).decode("ascii")
    payload = _api_request(
        api_base + "/v1/oauth2/token",
        method="POST",
        headers={
            "Authorization": "Basic " + credentials,
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "Accept-Language": "en_US",
        },
        body=b"grant_type=client_credentials",
        opener=opener,
    )
    token = payload.get("access_token")
    if not isinstance(token, str) or not 16 <= len(token) <= 8192 or any(c.isspace() for c in token):
        raise PayPalGatewayError("PayPal did not issue an access token.")
    return token


def _minor_to_major(amount_minor):
    if isinstance(amount_minor, bool) or not isinstance(amount_minor, int) or not 100 <= amount_minor <= 100_000_000:
        raise PayPalGatewayError("Invalid payment amount.")
    return "%d.%02d" % (amount_minor // 100, amount_minor % 100)


def create_order(*, payment_request_id: str, order_id: str, amount_minor: int,
                 currency: str, customer_email: str, product_name: str,
                 return_url: str, cancel_url: str, client_id=None,
                 client_secret=None, environment=None, opener=None) -> dict[str, str]:
    if not re.fullmatch(r"[0-9a-f-]{36}", str(payment_request_id)) or not re.fullmatch(r"[0-9a-f-]{36}", str(order_id)):
        raise PayPalGatewayError("Invalid payment identifier.")
    if currency != "PLN" or not isinstance(customer_email, str) or len(customer_email) > 254:
        raise PayPalGatewayError("Invalid payment details.")
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", customer_email):
        raise PayPalGatewayError("Invalid customer email.")
    if not isinstance(product_name, str) or not 1 <= len(product_name) <= 120:
        raise PayPalGatewayError("Invalid product name.")
    for value in (return_url, cancel_url):
        if not is_public_https_url(value, max_length=500):
            raise PayPalGatewayError("Checkout return URLs must use a public HTTPS destination.")
    formatted_amount = _minor_to_major(amount_minor)
    config = _configuration(client_id=client_id, client_secret=client_secret, environment=environment)
    token = _access_token(config, opener=opener)
    _, _, _, api_base, checkout_host = config
    payload = {
        "intent": "CAPTURE",
        "purchase_units": [{
            "reference_id": order_id,
            "custom_id": payment_request_id,
            "invoice_id": payment_request_id,
            "description": product_name,
            "amount": {"currency_code": "PLN", "value": formatted_amount},
        }],
        "payment_source": {
            "paypal": {
                "experience_context": {
                    "payment_method_preference": "IMMEDIATE_PAYMENT_REQUIRED",
                    "landing_page": "LOGIN",
                    "shipping_preference": "NO_SHIPPING",
                    "user_action": "PAY_NOW",
                    "return_url": return_url,
                    "cancel_url": cancel_url,
                }
            }
        },
    }
    result = _api_request(
        api_base + "/v2/checkout/orders",
        method="POST",
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Prefer": "return=representation",
            "PayPal-Request-Id": _idempotency_key("create", payment_request_id),
        },
        body=json.dumps(payload, separators=(",", ":"), allow_nan=False).encode("utf-8"),
        opener=opener,
    )
    order_ref = result.get("id")
    links = result.get("links")
    approval = next((item.get("href") for item in links if isinstance(item, dict) and item.get("rel") == "payer-action" and isinstance(item.get("href"), str)), None) if isinstance(links, list) else None
    if approval is None and isinstance(links, list):
        approval = next((item.get("href") for item in links if isinstance(item, dict) and item.get("rel") == "approve" and isinstance(item.get("href"), str)), None)
    try:
        parsed = urlsplit(approval) if isinstance(approval, str) else None
    except ValueError:
        parsed = None
    if (not isinstance(order_ref, str) or not re.fullmatch(r"[A-Z0-9]{10,32}", order_ref)
            or parsed is None or not is_public_https_url(approval, max_length=2048)
            or parsed.hostname != checkout_host or parsed.path not in {"/checkoutnow", "/checkoutnow/"}):
        raise PayPalGatewayError("PayPal returned an invalid approval link.")
    return {"id": order_ref, "url": approval}


def verify_webhook_event(event: dict, headers: dict[str, str], *, webhook_id=None,
                         client_id=None, client_secret=None, environment=None,
                         opener=None) -> bool:
    if not isinstance(event, dict) or not isinstance(event.get("id"), str) or not isinstance(event.get("event_type"), str):
        raise PayPalWebhookVerificationError("Invalid PayPal webhook event.")
    if webhook_id is None:
        try:
            webhook_id = EnvironmentSecretProvider().get("PAYPAL_WEBHOOK_ID") or ""
        except ValueError:
            raise PayPalWebhookVerificationError("PayPal webhook verification is not configured.") from None
    if not isinstance(webhook_id, str) or not 8 <= len(webhook_id) <= 256 or any(c.isspace() for c in webhook_id):
        raise PayPalWebhookVerificationError("PayPal webhook verification is not configured.")
    if not isinstance(headers, dict):
        raise PayPalWebhookVerificationError("Invalid PayPal transmission headers.")
    names = {
        "transmission_id": "PAYPAL-TRANSMISSION-ID",
        "transmission_time": "PAYPAL-TRANSMISSION-TIME",
        "transmission_sig": "PAYPAL-TRANSMISSION-SIG",
        "cert_url": "PAYPAL-CERT-URL",
        "auth_algo": "PAYPAL-AUTH-ALGO",
    }
    normalized = {key: headers.get(value) for key, value in names.items()}
    for value in normalized.values():
        if not isinstance(value, str) or not value or len(value) > 2048:
            raise PayPalWebhookVerificationError("Invalid PayPal transmission headers.")
    cert = urlsplit(normalized["cert_url"])
    if (cert.scheme != "https"
            or cert.hostname not in {"api.paypal.com", "api.sandbox.paypal.com", "api-m.sandbox.paypal.com"}
            or cert.path.startswith("/v1/notifications/certs/") is False
            or cert.username or cert.password or cert.port not in (None, 443)
            or cert.query or cert.fragment):
        raise PayPalWebhookVerificationError("Invalid PayPal certificate URL.")
    config = _configuration(client_id=client_id, client_secret=client_secret, environment=environment)
    token = _access_token(config, opener=opener)
    _, _, _, api_base, _ = config
    request_body = {
        "auth_algo": normalized["auth_algo"],
        "cert_url": normalized["cert_url"],
        "transmission_id": normalized["transmission_id"],
        "transmission_sig": normalized["transmission_sig"],
        "transmission_time": normalized["transmission_time"],
        "webhook_id": webhook_id,
        "webhook_event": event,
    }
    result = _api_request(
        api_base + "/v1/notifications/verify-webhook-signature",
        method="POST",
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json", "Accept": "application/json"},
        body=json.dumps(request_body, separators=(",", ":"), allow_nan=False).encode("utf-8"),
        opener=opener,
    )
    if result.get("verification_status") != "SUCCESS":
        raise PayPalWebhookVerificationError("PayPal webhook signature verification failed.")
    return True



def capture_order(*, paypal_order_id: str, payment_request_id: str, order_id: str,
                 amount_minor: int, currency: str, client_id=None,
                 client_secret=None, environment=None, opener=None) -> dict[str, str | int]:
    if not isinstance(paypal_order_id, str) or not re.fullmatch(r"[A-Z0-9]{10,32}", paypal_order_id):
        raise PayPalGatewayError("Invalid PayPal order identifier.")
    if not isinstance(payment_request_id, str) or not re.fullmatch(r"[0-9a-f-]{36}", payment_request_id):
        raise PayPalGatewayError("Invalid payment request identifier.")
    if not isinstance(order_id, str) or not re.fullmatch(r"[0-9a-f-]{36}", order_id):
        raise PayPalGatewayError("Invalid order identifier.")
    formatted_amount = _minor_to_major(amount_minor)
    if currency != "PLN":
        raise PayPalGatewayError("Invalid payment currency.")
    config = _configuration(client_id=client_id, client_secret=client_secret, environment=environment)
    token = _access_token(config, opener=opener)
    _, _, _, api_base, _ = config
    result = _api_request(
        api_base + "/v2/checkout/orders/" + paypal_order_id + "/capture",
        method="POST",
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Prefer": "return=representation",
            "PayPal-Request-Id": _idempotency_key("capture", payment_request_id),
        },
        body=b"{}",
        opener=opener,
    )
    if result.get("id") != paypal_order_id or result.get("status") != "COMPLETED":
        raise PayPalGatewayError("PayPal did not complete the order capture.")
    units = result.get("purchase_units")
    captures = None
    if isinstance(units, list):
        for unit in units:
            if not isinstance(unit, dict):
                continue
            if unit.get("custom_id") != payment_request_id or unit.get("reference_id") != order_id:
                continue
            payments = unit.get("payments")
            candidate = payments.get("captures") if isinstance(payments, dict) else None
            if isinstance(candidate, list):
                captures = candidate
                break
    if not captures:
        raise PayPalGatewayError("PayPal capture details are missing.")
    capture = next((item for item in captures if isinstance(item, dict) and item.get("status") == "COMPLETED"), None)
    if capture is None:
        raise PayPalGatewayError("PayPal capture is not completed.")
    amount = capture.get("amount")
    if not isinstance(amount, dict) or amount.get("currency_code") != "PLN" or amount.get("value") != formatted_amount:
        raise PayPalGatewayError("PayPal capture amount does not match the payment request.")
    capture_id = capture.get("id")
    if not isinstance(capture_id, str) or not re.fullmatch(r"[A-Z0-9]{8,32}", capture_id):
        raise PayPalGatewayError("PayPal returned an invalid capture identifier.")
    return {"id": capture_id, "order_id": paypal_order_id, "status": "COMPLETED",
            "amount_minor": amount_minor, "currency": "PLN"}


def settled_capture(event: dict) -> dict | None:
    if event.get("event_type") != "PAYMENT.CAPTURE.COMPLETED":
        return None
    resource = event.get("resource")
    if not isinstance(resource, dict):
        raise PayPalEventError("Invalid PayPal capture event.")
    if resource.get("status") != "COMPLETED":
        raise PayPalEventError("PayPal capture is not completed.")
    capture_id = resource.get("id")
    custom_id = resource.get("custom_id")
    invoice_id = resource.get("invoice_id")
    if custom_id in (None, ""):
        custom_id = invoice_id
    elif invoice_id not in (None, "") and invoice_id != custom_id:
        raise PayPalEventError("PayPal capture payment references do not match.")
    amount = resource.get("amount")
    related = resource.get("supplementary_data")
    related_ids = related.get("related_ids") if isinstance(related, dict) else None
    paypal_order_id = related_ids.get("order_id") if isinstance(related_ids, dict) else None
    if (not isinstance(event.get("id"), str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,255}", event["id"])
            or not isinstance(capture_id, str) or not capture_id
            or not isinstance(paypal_order_id, str) or not paypal_order_id):
        raise PayPalEventError("PayPal capture is missing required identifiers.")
    if custom_id is not None:
        if not isinstance(custom_id, str) or not re.fullmatch(r"[0-9a-f-]{36}", custom_id.lower()):
            raise PayPalEventError("PayPal capture payment reference is invalid.")
        custom_id = custom_id.lower()
    if not re.fullmatch(r"[A-Z0-9]{10,32}", paypal_order_id):
        raise PayPalEventError("PayPal capture order identifier is invalid.")
    if not re.fullmatch(r"[A-Z0-9]{8,32}", capture_id):
        raise PayPalEventError("PayPal capture identifier is invalid.")
    if not isinstance(amount, dict) or amount.get("currency_code") != "PLN":
        raise PayPalEventError("PayPal capture currency is invalid.")
    value = amount.get("value")
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,7}\.[0-9]{2}", value):
        raise PayPalEventError("PayPal capture amount must use two decimal places.")
    try:
        major = Decimal(value)
        minor = major * 100
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise PayPalEventError("PayPal capture amount is invalid.") from exc
    if not major.is_finite() or minor != minor.to_integral_value() or not 100 <= int(minor) <= 100_000_000:
        raise PayPalEventError("PayPal capture amount is invalid.")
    return {
        "event_id": event["id"],
        "capture_id": capture_id,
        "paypal_order_id": paypal_order_id,
        "payment_request_id": custom_id,
        "amount_minor": int(minor),
        "currency": "PLN",
    }
