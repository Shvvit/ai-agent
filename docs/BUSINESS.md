# Business workflows

## CRM
The local CRM stores manually entered leads, needs, pipeline state and estimated values. It does not discover prospects, scrape contact data, send messages or perform outreach.

## Proposal drafts
A lead can be converted into a local Markdown proposal draft. Drafts include client/need, scope, deliverables, price, currency and an expiry date. They are stored under `workspace/proposals/` and linked to the CRM record. The CLI exposes:

```text
/proposal-new <lead_id> | <title> | <scope> | <deliverables> | <price_minor_units> | <currency>
/proposals
```

The price is entered in minor currency units (for PLN, grosze). Draft creation does not send, publish or approve an offer. The user must review commercial/legal terms and send it manually. No revenue is guaranteed.

## Product lifecycle
Products move through idea, scoped, building, QA, ready and delivered states. The current generator creates static HTML landing pages. Delivery requires explicit approval; no production hosting or publishing is performed.
