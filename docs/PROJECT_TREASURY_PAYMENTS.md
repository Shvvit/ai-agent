# Astra project treasury and payment readiness

## What exists

The project treasury has two separate layers:

- The finance ledger records money movements that have already happened.
- The payment-control module records normalized, provider-confirmed successful payment events, reserves funds for payout requests, and queues recurring costs for review.

All amounts are integer minor units (grosz for PLN). Provider event IDs and payment IDs are unique, so webhook retries and duplicate success notifications cannot book the same receipt twice. Payment receipt and ledger insertion happen in one SQLite transaction.

## Important limits — no live money movement is enabled

This is not a bank account, wallet, payment institution, escrow service or payment gateway. No card numbers, bank credentials or customer payment details are stored. A legacy Stripe Checkout adapter exists in the cloud API, but it is not configured and no backend service is deployed. The project direction has changed to PayPal; the PayPal adapter and migration have not yet been implemented. Do not configure or activate live payments. The local desktop payment-control module remains provider-neutral; it may only record a provider payment after an adapter verifies the provider's official signature.

Payout requests reserve available ledger funds. A guardian-review approval only changes the request to `approved_manual_only`; Astra does not initiate a bank transfer. `reconcile_manual_payout` is for recording a transfer that has already been completed externally, with its bank reference. It does not send the transfer.

Recurring hosting/domain/server costs can be scheduled. When the operator presses the desktop action to queue due costs, Astra creates at most one review request per schedule and month. It does not run a background billing scheduler, charge a card or transfer money automatically. This is intentional until an eligible account holder, regulated provider, legal setup, verified beneficiary account and explicit production authorization exist.

## Required before real customer payments

1. A parent/legal guardian must help establish the legally appropriate contracting and payment arrangement for a project owner under 18. Verify current Polish business, consumer, tax and invoicing obligations with an appropriate professional or official source.
2. Select a payment provider whose current terms explicitly permit the actual account holder and business arrangement. Do not assume a minor can open or operate a merchant account.
3. Complete provider identity/business verification and configure secrets only in the hosting provider's secret manager. Never commit secrets, bank details, card data or webhook signing secrets to Git or send them in chat.
4. Implement and test that provider's official checkout, webhook signature verification, refunds/chargebacks and payout APIs in a dedicated adapter. The provider must settle funds to the separately designated project account.
5. Test only in provider sandbox first; obtain separate approval before any production activation or real transaction.

## Automatic bills

Astra can create recurring bill review items (for example hosting due on the 5th of each month), reserve their amount and prevent duplicate monthly requests. Automatic settlement requires a provider/bank API and a verified account with explicit spend controls. It is not enabled by this implementation.

## Safety model

- Never treat estimates, open orders or pending checkouts as revenue.
- Only a provider-verified `payment.succeeded` event may create income.
- Reject unverified events, non-success states, invalid amounts and currencies.
- Deduplicate both provider event ID and payment ID.
- Reserve pending and approved payouts before allowing another payout.
- Guardian approval is gated by the local environment secret `ASTRA_GUARDIAN_APPROVAL_TOKEN` (minimum 32 characters); the guardian should configure it outside Git and protect it with the operating system account controls. The app never displays or stores this token. Guardian approval and external transfer are separate actions.
- Record an expense only when the external transfer has actually occurred.
- No automatic top-ups, payment initiation, refunds or production transactions.


## Guardian approval secret

To enable the local approval state transition for a payout request, a parent/legal guardian must create a random secret of at least 32 characters and configure it as `ASTRA_GUARDIAN_APPROVAL_TOKEN` in the protected local environment. Do not place it in source control, chat, logs or a shared project file. This is a local workflow safeguard, not a substitute for OS account separation or a bank/provider's own authorization. It does not enable automatic transfers.


## Stripe Checkout integration (test-mode code only)

The cloud API contains a provider adapter and admin/customer flow for one-time PLN payments (test-mode code only; not connected to the user's account):

1. An administrator moves an order to `proposal` and enters the agreed final amount in the admin panel.
2. The server creates a pending payment request and a Stripe-hosted Checkout Session. The client receives only the hosted Checkout URL; Astra never receives or stores card details.
3. Stripe sends a signed webhook to `POST /api/cloud/stripe/webhook`. Astra checks the timestamped HMAC signature, event type, paid status, order/request identifiers, exact amount and PLN currency.
4. Only a verified, paid Checkout Session changes the order to `won` and inserts one gross-revenue ledger entry. Provider event, Checkout Session and PaymentIntent identifiers are unique, so webhook retries cannot double-book a payment.

The adapter uses the Python standard library only. Checkout creation uses Stripe's idempotency key and a 10-second network timeout. Webhook bodies are capped at 64 KiB and signatures older than five minutes are rejected.

### Current provider decision — PayPal, not configured

PayPal is the intended provider. The repository does **not** yet contain a PayPal checkout/capture/webhook adapter. The existing Stripe adapter is legacy code and must not be configured as the active provider. The Stripe-specific setup instructions in older project notes are superseded.

Before even a PayPal sandbox test, implement and review the PayPal OAuth client, order creation/capture, official webhook verification, idempotent PostgreSQL event persistence, bounded network handling, and migration/integration tests. Keep live mode disabled by default and require an independent explicit authorization before any live credentials or production payment flow are configured. No PayPal credentials or account details have been provided or stored.

### Payouts and hosting bills

No provider currently collects project payments through Astra. When a PayPal integration is implemented and approved, funds will be held by the verified PayPal account under PayPal's terms; Astra must not treat that balance as a bank account or unrestricted project wallet. Withdrawals, eligibility, timing and fees will be controlled by the provider and receiving bank. Astra does not initiate payouts.

For automatic hosting settlement, the practical arrangement is: Stripe pays out to the dedicated project bank account on an agreed schedule, and the hosting provider charges a payment method attached to that same project account. This is not a direct transfer from Stripe to Render. Do not use a personal card or mix funds until the adult account holder has established the lawful arrangement and verified the provider's billing methods.

### Not implemented / not enabled

- Live-mode payment collection, refunds, disputes/chargebacks, tax invoices and reconciliation of provider fees.
- Stripe balance/payout synchronization or a live payout API.
- Automatic payment directly from Stripe to Render or any other supplier.
- Production backend deployment or provider account configuration.

The cloud gross-revenue ledger is an accounting record of verified successful payments, not a live available-balance display. Fees, refunds, disputes and payouts must be reconciled before treating it as spendable cash.


## Verification record

The Stripe adapter, API routes, PostgreSQL ledger and panel were verified on commit `f275e6e55c0659300d8ae1ffce76f102934bae2d`:

- Ubuntu Python 3.12/3.13: 539 passed + 8 skipped per version.
- Windows Python 3.12/3.13: 535 passed + 12 skipped per version.
- macOS Python 3.12/3.13: 537 passed + 10 skipped per version.
- Total unit/regression suite: 3,222 passed, 60 skipped, 0 failed.
- PostgreSQL integration: 8 passed.
- Dependency audits: passed.
- Windows installer build and install/uninstall data-safety smoke test: passed.
- CI runs: [Astra tests](https://github.com/Shvvit/ai-agent/actions/runs/50397036895), [macOS compatibility](https://github.com/Shvvit/ai-agent/actions/runs/50397036870), [Windows installer](https://github.com/Shvvit/ai-agent/actions/runs/50397036846).

The Stripe Services Agreement states that users aged 13 or older but below the age of majority must have a parent/legal guardian act as the account representative; users under 13 cannot use Stripe. The guardian is legally bound as representative. Account acceptance and the exact Polish contracting/tax structure still require confirmation by the guardian and provider.

**Current activation status:** code and automated CI are complete; the Stripe Sandbox account is not connected and live payments are not active. The existing Render project URL serves a Static Site rooted at `web`, not this cloud API. A separate backend Web Service has not been provisioned; a backend deployment and private test credentials are still required even to exercise a public test checkout. Production credentials, live payments, payouts and supplier billing remain disabled. Do not follow legacy Stripe setup notes; the PayPal sandbox implementation and checklist are not yet available.


## Provider decision update — 2026-12-26

The project owner selected PayPal instead of Stripe as the intended payment provider. Current repository code still contains a legacy Stripe cloud adapter; this is not a completed PayPal integration. The next code task is a PayPal sandbox adapter, verified webhook/capture flow, idempotent PostgreSQL persistence and migration tests. No credentials were provided, no provider API was called, and no live payments or production deployment are authorized. Account eligibility, legal ownership, tax and contracting arrangements must be confirmed by the responsible adult/account holder before any real payment setup.
