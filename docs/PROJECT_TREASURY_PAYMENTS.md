# Astra project treasury and payment readiness

## What exists

The project treasury has two separate layers:

- The finance ledger records money movements that have already happened.
- The payment-control module records normalized, provider-confirmed successful payment events, reserves funds for payout requests, and queues recurring costs for review.

All amounts are integer minor units (grosz for PLN). Provider event IDs and payment IDs are unique, so webhook retries and duplicate success notifications cannot book the same receipt twice. Payment receipt and ledger insertion happen in one SQLite transaction.

## Important limits — no live money movement is enabled

This is not a bank account, wallet, payment institution, escrow service or payment gateway. No card numbers, bank credentials or customer payment details are stored. No payment provider is selected or configured. The normalized event method may only be called by a future provider adapter after its official signature verification succeeds.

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
