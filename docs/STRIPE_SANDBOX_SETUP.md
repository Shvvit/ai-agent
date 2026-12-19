# Stripe Sandbox — configuration and safe verification

## Current status

Astra's Stripe Checkout adapter is implemented in the cloud API. It creates one-time PLN Checkout Sessions, verifies signed Stripe webhook events and records verified gross receipts in the PostgreSQL cloud ledger. The adapter has automated tests, but it is not currently connected to the Stripe account created in the Dashboard.

The existing Render resource named `Astra` is a **Static Site** with root directory `web`. It serves the marketing website only; it does not run `api.cloud_server:create_app()`. The separate `astra-cloud` backend and PostgreSQL database are described in the Blueprint. The backend must be provisioned in the Frankfurt region before Stripe webhooks can be received.

## Adult account representative

The user is 13. A parent/legal guardian must act as the Stripe account representative and must personally review and complete account setup and verification. Do not enter false company details or represent an unregistered project as an already registered company. The adult must determine the legally appropriate contracting, tax, invoicing and bank-account arrangement in Poland before accepting customer payments.

## What to do in Stripe Sandbox

1. Stay in the Sandbox environment. Do not select or activate Live mode.
2. In the Stripe Dashboard, open Developers / API keys for the Sandbox and reveal the **test secret key**. It starts with `sk_test_`.
3. Keep the key private. Do not paste it into ChatGPT, GitHub, source files, screenshots, issue trackers or public messages.
4. Once the separate Astra cloud backend exists, add the key to that backend's private environment/secret settings as `STRIPE_SECRET_KEY`.
5. In the Sandbox webhook settings, create an endpoint for the backend's public HTTPS URL plus `/api/cloud/stripe/webhook`. Subscribe to:
   - `checkout.session.completed`
   - `checkout.session.async_payment_succeeded`
6. Reveal the endpoint's signing secret (starts with `whsec_`) and add it privately to the backend as `STRIPE_WEBHOOK_SECRET`.
7. Set `ASTRA_PUBLIC_BASE_URL` to the backend's HTTPS origin (scheme + host only, no path).
8. Keep `ASTRA_STRIPE_LIVE_ENABLED` unset or set to `false`. Never use an `sk_live_` key in this test configuration.

The Stripe webhook signing secret is different from the API secret key. Both are confidential.

## Backend configuration required

The Blueprint defines a free Python Web Service and a free PostgreSQL database in Frankfurt. It derives `ASTRA_ALLOWED_ORIGIN` and `ASTRA_PUBLIC_BASE_URL` from Render's own `RENDER_EXTERNAL_URL`, and keeps public registration disabled. The database connection is the private Render connection string; the application now enforces TLS by adding `sslmode=require` when Render omits that parameter.

The initial Blueprint setup asks for only:
- `ASTRA_ADMIN_EMAIL` — the administrator login email.
- `ASTRA_ADMIN_PASSWORD` — a private password of at least 16 characters.

Do not enter either value in ChatGPT or commit them to Git. After the backend is created, add `STRIPE_SECRET_KEY` and `STRIPE_WEBHOOK_SECRET` privately in Render's Environment page once the Stripe Sandbox credentials are ready. Keep `ASTRA_STRIPE_LIVE_ENABLED=false`.

**Free-tier limitations:** the Render Postgres free database is limited to 1 GB, has no backups, and expires 30 days after creation. It is suitable only for short-lived integration testing, not customer production data. After expiry, Render provides a 14-day upgrade grace period and then deletes the database. The free web service spins down after 15 minutes without inbound traffic and may take about a minute to wake. Free services can also be suspended if workspace usage limits are exceeded. Check the Render Billing page and set a workspace spend limit before applying the Blueprint if a payment method is attached. Never upgrade any resource to a paid plan.

The Blueprint is configured for manual deploys (`autoDeployTrigger: off`) so later commits to the shared work branch do not silently redeploy the public test backend.

## End-to-end test checklist (after an authorized test backend is available)

- Confirm `/healthz` responds successfully.
- Confirm the backend environment contains the test key and webhook secret (check variable names only; never print values).
- Create a test customer/order and move it to the `proposal` state through the admin panel.
- Create a payment request for an agreed test amount in PLN.
- Open the generated Stripe-hosted Checkout URL and use Stripe's official test payment details from its documentation.
- Confirm the signed webhook is accepted and the order moves to `won`.
- Confirm exactly one gross-revenue ledger entry is recorded, even if the same webhook is delivered again.
- Test cancellation, declined test payment, malformed signature, stale signature, wrong amount/currency, duplicate event and duplicate PaymentIntent.
- Confirm no card details or secret values are stored by Astra.

A successful checkout page redirect alone is not proof of payment. Only the verified webhook may mark the order paid.

## Boundaries

- Sandbox transactions are simulated and do not pay out real money or cover hosting bills.
- The gross ledger is not a live Stripe balance and does not subtract Stripe fees, refunds or disputes.
- Astra does not currently initiate payouts or pay Render directly.
- Live payments, live payouts, production deployment, paid resources and automatic hosting billing remain disabled.
- The free Render database is disposable test infrastructure with a 30-day lifetime; do not store real customer data or rely on it for durable records.
- A real payment setup requires the adult representative, legal/business verification, an appropriate project bank account and separate authorization.

## Verification

The latest documentation/configuration commit has GitHub Actions checks for Ubuntu and Windows Python 3.12/3.13, macOS Python 3.12/3.13, PostgreSQL integration, package smoke tests and dependency audits. See the latest runs linked from the repository Actions tab. These automated checks verify code, not a connection to the user's Stripe Sandbox account or a live deployed backend.
