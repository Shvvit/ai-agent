# Astra project treasury and payment readiness

## What exists

The project treasury has two separate layers:

- The local finance ledger records money movements that have already happened.
- The cloud PostgreSQL ledger records a payment only after PayPal's authoritative webhook-verification API confirms the event and the capture matches the stored payment request, PayPal order ID, amount and PLN currency.

All amounts are integer minor units (grosz for PLN). Payment request, provider event and PayPal capture identifiers are unique. The payment event, ledger income, payment status and order status are committed in one PostgreSQL transaction. Webhook retries cannot create a second ledger entry for a settled request.

## Current implementation — PayPal Sandbox

Implemented in code:

- OAuth client-credentials token flow over HTTPS with bounded response size and 10-second timeout.
- PayPal Checkout Orders v2 creation with CAPTURE intent, PLN amount, stable UUID idempotency key and server-controlled return/cancel URLs.
- Authenticated capture endpoint on PayPal return. It binds the request to the customer/admin session, tenant/order, stored payment request, PayPal order ID, request UUID, exact amount and PLN currency before calling the PayPal capture API. The UI never supplies an amount for capture.
- Strict validation of provider order ID and approval URL host.
- PayPal's official verify-webhook-signature API, using the configured webhook ID and transmission headers. Astra does not download or trust a certificate URL itself.
- Capture responses are checked for COMPLETED status, exact amount/currency, payment-request custom_id and Astra order reference_id. The API response alone does not credit the ledger.
- Settlement only for PAYMENT.CAPTURE.COMPLETED, with COMPLETED capture status, PLN currency, exact two-decimal amount, payment-request UUID and related PayPal order ID.
- PostgreSQL migration for PayPal order/capture IDs while retaining legacy Stripe identifiers for historical records.
- Live environment blocked unless ASTRA_PAYPAL_LIVE_ENABLED=true; default environment is Sandbox.

Automated tests use mocked HTTP responses and cover OAuth, order creation, capture, authenticated return, tenant binding, authoritative webhook verification and idempotent PostgreSQL settlement. **No PayPal credentials have been configured, no external Sandbox API has been called and the end-to-end provider flow is not yet verified.** The Cloud service is not deployed. The legacy Stripe adapter and webhook route remain only for old Stripe payment records; new checkout requests use PayPal.

## Important limits — no live money movement is enabled

Astra is not a bank account, wallet, payment institution, escrow service or payment gateway. No card numbers, bank credentials or customer payment details are stored. Astra does not hold customer funds, initiate payouts, charge a card, refund payments or transfer money automatically.

Payout requests in the local finance module reserve available ledger funds. A guardian-review approval only changes the request to approved_manual_only; Astra does not initiate a bank transfer. reconcile_manual_payout records a transfer that has already been completed externally, with its bank reference.

Recurring hosting/domain/server costs can be scheduled for review. Astra does not run a background billing scheduler, charge a card or transfer money automatically.

## Configuration — sandbox only

The following values belong only in the private secret manager of a separately approved Cloud backend. Never commit populated values or send them in chat:

- PAYPAL_ENVIRONMENT=sandbox
- PAYPAL_CLIENT_ID
- PAYPAL_CLIENT_SECRET
- PAYPAL_WEBHOOK_ID
- ASTRA_PUBLIC_BASE_URL — HTTPS origin only, no path.

Register the webhook endpoint as POST /api/cloud/paypal/webhook in the matching PayPal Sandbox app and subscribe to PAYMENT.CAPTURE.COMPLETED. The webhook ID must be the ID returned by that exact Sandbox app. Do not mix Sandbox and Live credentials or webhook IDs.

Do not configure Live credentials or set ASTRA_PAYPAL_LIVE_ENABLED=true without separate authorization after legal/provider verification and production-readiness review.

## Required before real customer payments

1. A parent/legal guardian must establish the legally appropriate contracting and payment arrangement for a project owner under 18. Verify current Polish business, consumer, tax and invoicing obligations with an appropriate professional or official source.
2. Confirm that PayPal's current terms permit the actual account holder and business arrangement. Do not assume a minor can open or operate a merchant account.
3. Complete provider identity/business verification and configure secrets only in the hosting provider's secret manager.
4. Provision and secure the Cloud backend, configure Sandbox credentials privately, register the Sandbox webhook and perform a real end-to-end Sandbox checkout/capture/webhook test.
5. Test duplicate webhook delivery, invalid signatures, mismatched amount/currency/order, provider outage, refund/chargeback reconciliation and database recovery.
6. Obtain separate approval before any production deployment, Live credential configuration or real transaction.

## Safety model

- Never treat estimates, open orders or pending checkouts as revenue.
- Only a PayPal-verified PAYMENT.CAPTURE.COMPLETED event can create income.
- Reject unverified events, non-completed captures, invalid identifiers, amounts and currencies.
- Deduplicate provider event ID, payment request ID and PayPal capture ID.
- Provider network errors return a retryable 503; invalid webhook signatures return 400.
- No automatic top-ups, payment initiation, refunds or production transactions.

## Not implemented / not enabled

- External PayPal Sandbox account verification and end-to-end checkout test.
- Live-mode payment collection, refunds, disputes/chargebacks, tax invoices and provider-fee reconciliation.
- PayPal balance/payout synchronization or a payout API.
- Automatic payment to Render or any other supplier.
- Production backend deployment, monitoring, durable backup policy or incident response.

The cloud gross-revenue ledger is an accounting record of verified successful captures, not a live available-balance display. Fees, refunds, disputes and payouts must be reconciled before treating it as spendable cash.

## Legacy Stripe support

api/stripe_gateway.py and /api/cloud/stripe/webhook remain only to avoid losing the ability to process already-created historical Stripe requests. New payment requests use provider='paypal'; legacy Stripe rows are migrated to provider='stripe_legacy'. Do not configure new Stripe credentials or create new Stripe checkout sessions.
