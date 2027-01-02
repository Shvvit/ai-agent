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


## CLI lifecycle controls
Use `/product-advance <id> | <qa_notes>` to move a product through its lifecycle. The command records QA notes when moving into QA, applies the automated artifact gate before `ready`, and asks for an exact `DELIVER` confirmation before delivery. Use `/lead-update <id> | <status> | <notes>` to update a locally tracked lead. These commands do not contact customers or publish products.

## Delivery package
After a product reaches `ready` (or `delivered`), `/product-package <id>` creates a local ZIP under `workspace/products/<id>/delivery-package.zip`. It contains the HTML artifact, a handover guide and a JSON manifest with the artifact SHA-256 and QA evidence. The command rechecks the artifact fingerprint and static HTML gate before packaging. The ZIP is not uploaded, emailed, hosted or published; browser/device acceptance and deployment remain manual responsibilities.

## CRM activity history
Every lead has a local, persistent activity timeline. Lead creation, status/note changes, storefront-order conversion, proposal drafts and outreach drafts are recorded with UTC timestamps. The desktop CRM exposes the timeline for the selected lead. Event summaries are bounded, the event type is validated, and foreign keys keep events tied to an existing lead. Recording an outreach draft does not send it.


## CRM tasks and deadlines
Each lead can have local tasks with a title, optional description and optional ISO 8601 deadline. Deadlines must include a timezone and are normalized to UTC. Tasks support `open`, `done` and `cancelled` states; creating or updating a task records a lead activity event. The desktop CRM lets the operator add a task and mark it complete. No reminders are sent externally.


## Lead tasks and deadlines
The desktop CRM provides a per-lead task list. Tasks support an optional ISO 8601 deadline with an explicit timezone offset, a bounded description and the states `open`, `done` and `cancelled`. Creating or changing a task appends a local CRM timeline event. The CLI exposes:

```text
/lead-tasks <lead_id>
/lead-task-add <lead_id> | <title> | <ISO 8601 deadline or empty> | <description>
/lead-task-update <task_id> | <open|done|cancelled>
```

Deadlines are normalized to UTC. These tasks are local reminders/workflow records; they do not send messages or trigger external actions.


## Sales overview and lead readiness

The CLI command `/sales` reports CRM counts by pipeline state, estimated value of open leads, estimated value of won records, and the ten most complete lead records. It uses only locally stored CRM fields and does not search the web, scrape businesses, infer buying intent or contact anyone.

The 0–100 readiness score measures record completeness only: company name (15), described need (30), HTTPS source URL (25), business-contact field for manual verification (20), and an indicative estimate (10). It is **not** a probability of winning a sale or a recommendation to contact a person. Each record includes missing evidence and a suggested manual next step. A lost lead is explicitly marked as do-not-contact; a won lead is not counted as received revenue. CRM estimates remain separate from the finance ledger, where only actual received income should be recorded.


The desktop CRM exposes the same report through **Raport sprzedaży**. The average completeness is calculated across every CRM record; the ranked list is only a display shortlist. Terminal control characters in company names are neutralized before the CLI/desktop report displays them.


## CRM input safety
Lead company, need, contact and source fields reject terminal/control characters. Source URLs are parsed defensively, including authority/port validation; malformed IPv6 authorities and out-of-range ports are rejected without leaking parser exceptions. CRM event summaries reject terminal escape/control characters, and event APIs validate lead references before database binding. CSV import remains local-only and does not fetch or contact source URLs.


## Wewnętrzne szacunki i przykładowe pakiety

Obecny generator obsługuje statyczne, jednostronicowe strony HTML/landing pages. Wstępne zakresy, ceny bazowe, wyłączenia oraz wymagania przed ofertą opisuje [COMMERCIAL_PACKAGES.md](COMMERCIAL_PACKAGES.md). Są to wewnętrzne szacunki, nie publiczny cennik ani wiążąca oferta.
