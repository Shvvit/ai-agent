# Local order notifications and moneybox

## Order notifications

Astra Desktop polls the shared local SQLite order store every 10 seconds while the desktop app is open. Newly received order IDs are persisted in a deduplication table and trigger one desktop alert. The first poll seeds existing orders silently, so restarting the app does not replay old alerts. The notification history is bounded to 2,000 IDs.

The local intake server is bound to loopback only. A customer on another device or the public Internet cannot submit an order to this local server. The public static website currently has no deployed authenticated order API, and no hosting/tunnel is configured. Therefore online order acceptance while the PC is off is not available. Do not expose the development server by changing its bind address.

## Moneybox and real payments

The existing finance ledger stores manually entered income and expenses in integer grosz. Treasury calculates and records a monthly profit allocation. This is bookkeeping only:
- It does not provide a bank account, payment link, card checkout, transfer, escrow, wallet or refund.
- A ledger entry must be added only after the actual payment has been independently confirmed by the account holder.
- Never ask a customer to send money to an account that is not legally authorized for this business activity.
- The project owner is under 18; any real payment account, contract, invoicing/tax setup and customer payment arrangement must be handled with an appropriately involved parent/legal guardian and checked against applicable Polish rules.
- No payment credentials or bank details should be entered into source code, chat, logs or GitHub.

Until a compliant payment arrangement exists, use the moneybox to track verified receipts and costs only. It must never display a planned estimate or unpaid order as received revenue.

## Offline-agent boundary

Without a configured remote model, Astra can run its deterministic local modules: task persistence, CRM, project records, scheduled CSV automation, order intake on the same PC, local order alerts, accounting and approved sandbox tools. It cannot autonomously understand arbitrary natural-language instructions, generate arbitrary applications/code, negotiate with clients or create a website. No local inference or paid API calls are enabled.


## Treasury payment-control extension

The local Skarbonka now includes a provider-neutral control queue for normalized provider-verified receipts, payout reservations and recurring-cost review requests. It still does not accept or hold money. A successful provider event may be recorded only after a future provider adapter performs official signature verification. Payout requests require guardian review and are reconciled only after an external transfer has actually been made. Recurring hosting/domain costs create review items, not automatic payments. See [Project treasury payment readiness](PROJECT_TREASURY_PAYMENTS.md).
