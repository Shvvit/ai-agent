from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from security.public_url import is_public_https_url
from security.secrets import EnvironmentSecretProvider


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class StripeGatewayError(RuntimeError):
    """Safe error raised by the Stripe adapter."""


def _required_secret(secret_key: str | None = None) -> str:
    if secret_key is None:
        try:
            key = EnvironmentSecretProvider().get("STRIPE_SECRET_KEY") or ""
        except ValueError:
            raise StripeGatewayError("Stripe is not configured.") from None
    else:
        key = secret_key
    if not isinstance(key, str) or not key.startswith(("sk_test_", "sk_live_")):
        raise StripeGatewayError("Stripe is not configured.")
    if key.startswith("sk_live_") and os.environ.get("ASTRA_STRIPE_LIVE_ENABLED", "").lower() != "true":
        raise StripeGatewayError("Live payments are disabled until separately authorized.")
    return key


def create_checkout_session(*, payment_request_id: str, order_id: str, amount_minor: int,
                            currency: str, customer_email: str, product_name: str,
                            success_url: str, cancel_url: str, secret_key: str | None = None,
                            opener=None) -> dict[str, str]:
    key = _required_secret(secret_key)
    if not re.fullmatch(r"[0-9a-f-]{36}", payment_request_id) or not re.fullmatch(r"[0-9a-f-]{36}", order_id):
        raise StripeGatewayError("Invalid payment identifier.")
    if isinstance(amount_minor, bool) or not isinstance(amount_minor, int) or not 100 <= amount_minor <= 100_000_000:
        raise StripeGatewayError("Invalid payment amount.")
    if currency != "PLN" or not isinstance(customer_email, str) or len(customer_email) > 254:
        raise StripeGatewayError("Invalid payment details.")
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", customer_email):
        raise StripeGatewayError("Invalid customer email.")
    if not isinstance(product_name, str) or not 1 <= len(product_name) <= 120:
        raise StripeGatewayError("Invalid product name.")
    if any(not is_public_https_url(value, max_length=500) for value in (success_url, cancel_url)):
        raise StripeGatewayError("Checkout return URLs must use a public HTTPS destination.")
    fields = {
        "mode": "payment", "success_url": success_url, "cancel_url": cancel_url,
        "customer_email": customer_email, "client_reference_id": order_id,
        "metadata[payment_request_id]": payment_request_id, "metadata[order_id]": order_id,
        "line_items[0][price_data][currency]": "pln",
        "line_items[0][price_data][product_data][name]": product_name,
        "line_items[0][price_data][unit_amount]": str(amount_minor),
        "line_items[0][quantity]": "1",
    }
    credentials = base64.b64encode((key + ":").encode("ascii")).decode("ascii")
    request = Request("https://api.stripe.com/v1/checkout/sessions",
        data=urlencode(fields).encode("ascii"),
        headers={"Authorization": "Basic " + credentials,
                 "Content-Type": "application/x-www-form-urlencoded",
                 "Idempotency-Key": "astra-payment-" + payment_request_id},
        method="POST")
    try:
        response = (opener(request, timeout=10) if opener is not None
                    else build_opener(_NoRedirect()).open(request, timeout=10))
        final_url = getattr(response, "geturl", lambda: "https://api.stripe.com/v1/checkout/sessions")()
        try:
            final = urlsplit(final_url) if isinstance(final_url, str) else None
            final_port = final.port if final is not None else None
        except ValueError:
            raise StripeGatewayError("Stripe API redirected to an unexpected destination.") from None
        if (final is None or final.scheme != "https" or final.hostname != "api.stripe.com"
                or final.username is not None or final.password is not None
                or final_port not in (None, 443) or final.fragment):
            raise StripeGatewayError("Stripe API redirected to an unexpected destination.")
        raw = response.read(65537)
        if len(raw) > 65536:
            raise StripeGatewayError("Stripe response exceeded the size limit.")
        payload = json.loads(raw.decode("utf-8"))
    except HTTPError as exc:
        raise StripeGatewayError("Stripe rejected the checkout request.") from exc
    except (URLError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise StripeGatewayError("Stripe checkout is temporarily unavailable.") from exc
    checkout_url = payload.get("url") if isinstance(payload, dict) else None
    try:
        parsed_checkout = urlsplit(checkout_url) if isinstance(checkout_url, str) else None
        checkout_port = parsed_checkout.port if parsed_checkout is not None else None
    except ValueError as exc:
        raise StripeGatewayError("Stripe returned an invalid checkout session.") from exc
    if (not isinstance(payload, dict) or not isinstance(payload.get("id"), str)
            or not payload["id"].startswith("cs_") or parsed_checkout is None
            or not is_public_https_url(checkout_url, max_length=2048)
            or parsed_checkout.hostname != "checkout.stripe.com"):
        raise StripeGatewayError("Stripe returned an invalid checkout session.")
    return {"id": payload["id"], "url": payload["url"]}


def verify_webhook_signature(payload: bytes, signature_header: str, webhook_secret: str,
                             *, now: int | None = None, tolerance_seconds: int = 300) -> dict:
    if not isinstance(payload, bytes) or len(payload) > 65536:
        raise StripeGatewayError("Invalid webhook payload.")
    if not isinstance(webhook_secret, str) or not webhook_secret.startswith("whsec_"):
        raise StripeGatewayError("Webhook verification is not configured.")
    if not isinstance(signature_header, str) or len(signature_header) > 2048:
        raise StripeGatewayError("Missing or invalid Stripe signature.")
    values: dict[str, list[str]] = {}
    for part in signature_header.split(","):
        key, sep, value = part.strip().partition("=")
        if sep:
            values.setdefault(key, []).append(value)
    try:
        timestamp = int(values["t"][0])
    except (KeyError, ValueError, IndexError) as exc:
        raise StripeGatewayError("Invalid Stripe signature timestamp.") from exc
    current = int(time.time()) if now is None else int(now)
    if tolerance_seconds < 1 or abs(current - timestamp) > tolerance_seconds:
        raise StripeGatewayError("Stripe webhook signature is outside the allowed time window.")
    signed = str(timestamp).encode("ascii") + b"." + payload
    expected = hmac.new(webhook_secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
    if not any(hmac.compare_digest(expected, candidate) for candidate in values.get("v1", [])):
        raise StripeGatewayError("Stripe webhook signature verification failed.")
    try:
        event = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise StripeGatewayError("Invalid Stripe webhook JSON.") from exc
    if not isinstance(event, dict) or not isinstance(event.get("id"), str) or not isinstance(event.get("type"), str):
        raise StripeGatewayError("Invalid Stripe event structure.")
    return event


def settled_checkout(event: dict) -> dict | None:
    if event.get("type") not in {"checkout.session.completed", "checkout.session.async_payment_succeeded"}:
        return None
    data = event.get("data")
    session = data.get("object") if isinstance(data, dict) else None
    if not isinstance(session, dict) or session.get("object") != "checkout.session":
        raise StripeGatewayError("Invalid Checkout Session event.")
    if session.get("mode") != "payment" or session.get("payment_status") != "paid":
        return None
    metadata = session.get("metadata")
    if not isinstance(metadata, dict):
        raise StripeGatewayError("Checkout Session metadata is missing.")
    payment_intent = session.get("payment_intent")
    if isinstance(payment_intent, dict):
        payment_intent = payment_intent.get("id")
    required = {
        "event_id": event["id"], "session_id": session.get("id"),
        "payment_intent_id": payment_intent,
        "payment_request_id": metadata.get("payment_request_id"),
        "order_id": metadata.get("order_id"),
        "amount_minor": session.get("amount_total"), "currency": session.get("currency"),
    }
    for key in ("event_id", "session_id", "payment_intent_id", "payment_request_id", "order_id"):
        if not isinstance(required[key], str) or not required[key]:
            raise StripeGatewayError("Paid Checkout Session is missing identifiers.")
    if isinstance(required["amount_minor"], bool) or not isinstance(required["amount_minor"], int) or required["amount_minor"] <= 0:
        raise StripeGatewayError("Paid Checkout Session has an invalid amount.")
    if required["currency"] != "pln":
        raise StripeGatewayError("Paid Checkout Session has an unexpected currency.")
    return {
        "event_id": required["event_id"], "session_id": required["session_id"],
        "payment_intent_id": required["payment_intent_id"],
        "payment_request_id": required["payment_request_id"], "order_id": required["order_id"],
        "amount_minor": required["amount_minor"], "currency": "PLN",
    }
