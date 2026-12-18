# Treasury and profit allocation

The local treasury is an accounting and planning module, not a bank or payment processor.

## Default split

The initial editable split of positive monthly net profit is:
- Owner: 60%
- Safety reserve: 15%
- Growth and server: 15%
- Operating fund: 10%

The split is applied only after recorded costs and tax expenses have been entered as expenses in the finance ledger. It does not estimate taxes or verify bank balances.

## Workflow

1. Record actual income and expenses in the append-only finance ledger.
2. Preview monthly net profit and the proposed allocation.
3. Explicitly save one allocation snapshot for that month.
4. Review historical snapshots. A month can only be allocated once; the stored snapshot is immutable even if the default split changes later.

Amounts use integer grosz and largest-remainder rounding, so allocated buckets always add up exactly to net profit. No transfer, withdrawal, purchase, tax filing or payment is initiated. Bank reconciliation and owner withdrawals remain manual.

All percentages are editable per currency. The default split is 60/15/15/10, not a guaranteed or tax-optimized recommendation.


## Payment-control extension

A separate provider-neutral control module adds idempotent recording of provider-verified successful receipts, available-ledger calculations, payout reservations, and monthly recurring-cost review requests. It does not replace a bank/payment account or initiate transfers. See [Project treasury payment readiness](PROJECT_TREASURY_PAYMENTS.md) for the exact activation requirements and legal/guardian boundaries.
