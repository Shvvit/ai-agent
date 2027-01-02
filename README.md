# Astra AI

Astra AI is a PC-first, local-first agent foundation. Local task state, projects, memory, business tracking and workspace files are stored locally. Model inference is remote-only and remains **disabled by default**.

## Current development branch

`work/pc-first-no-model`

## Current capabilities

- Offline CLI, task persistence and crash recovery.
- Project-scoped local text memory.
- Remote OpenAI-compatible model connector with file-tool calling, enabled only by explicit configuration.
- Persistent local monthly budget guard and usage accounting.
- SQLite automation scheduler with cross-process leases, crash recovery and retry backoff.
- Standalone cross-platform `astra-worker` process for scheduled tasks.
- Persistent local specialist-orchestration history in SQLite, with per-role output checkpoints, a lease heartbeat and safe retry of only unfinished tool-free specialist roles.
- Local CRM, deterministic static-application generator (1–8 anchored views from a bounded JSON manifest), static HTML QA, integrity-linked ZIP handover packages and proposal-draft generation (manual review/send only).
- Workspace path protection, bounded 2 MB atomic file I/O, secret/database path denial, bounded directory listing, Python syntax-only validation and deterministic static HTML QA.
- Python syntax validation without execution; explicit `/run-python` confirmation for sandboxed execution.
- Hash-chained audit log and verified SQLite backup/restore utilities.

## Safety and limitations

- No local inference, no Ollama.
- No API request unless `AI_ENABLED=true` and all model, credential and pricing settings are provided.
- The local budget is not a provider-side billing cap; configure an independent provider spending limit.
- Sandboxed Python execution is currently Linux-only and fails closed without bubblewrap/prlimit.
- No full GUI/browser automation, automated lead outreach, production publishing or production deployment.
- Scheduled job delivery is at-least-once; handlers with external side effects must be idempotent.
- No purchases, subscriptions, financial transactions or outbound offers without separate approval.

## Install and test

Requires Python 3.12 or 3.13.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest
astra
```

Run the automation worker in a second terminal:

```powershell
astra-worker
```

CLI commands include `/help`, `/status`, `/health`, `/modules`, `/tasks`, `/budget`, `/audit`, `/backup`, `/jobs`, `/leads`, `/lead-update`, `/products`, `/product-advance`, `/schedule`, `/lead-add`, `/product-new`, `/product-build`, `/product-package`, `/product-package-v2`, `/product-package-v2-verify`, `/product-assets`, `/proposal-new`, `/proposals` and `/run-python`.

See [PROJECT_STATE.md](PROJECT_STATE.md), [docs/AUTOMATION.md](docs/AUTOMATION.md), [docs/SECURITY.md](docs/SECURITY.md), [docs/MODELS.md](docs/MODELS.md) and [docs/ORDER_NOTIFICATIONS.md](docs/ORDER_NOTIFICATIONS.md).


## Windows desktop application

Astra includes a lightweight Tk desktop interface. On Windows, with Python 3.12 or 3.13 installed, extract the repository ZIP and run `Set-ExecutionPolicy -Scope Process Bypass` followed by `./scripts/install-windows.ps1 -CreateDesktopShortcut` in PowerShell from the repository root. See [Windows desktop installation](docs/DESKTOP_WINDOWS.md). The desktop command is `astra-desktop`; it runs scheduled automation in the background while the window is open. The standalone `astra-worker` remains available for independent operation. The existing CLI remains available as `astra`. Python 3.14 is not supported by the current package metadata.


### Local order-intake API (Stage 2)
The storefront can submit quote requests to the local API. Start it from the repository root with `py -3.12 -m api.server` (or `astra-api` after package installation). It serves the storefront at `http://127.0.0.1:8765/` and listens on `127.0.0.1:8765` by default, storing requests in the shared per-user Astra data directory (`orders.db`). The API is a local-development foundation, not a production hosting configuration. See [docs/ORDER_INTAKE_API.md](docs/ORDER_INTAKE_API.md) for request fields, limitations and security requirements. Payments are not enabled; optional reference images are stored only in private local storage. A deterministic offline CSV report automation is also available through `astra-worker`.

## Local treasury and profit allocation

Astra includes a local accounting planner with an editable default net-profit split (owner 60%, reserve 15%, growth/server 15%, operating fund 10%). It allocates only recorded income less recorded expenses, preserves one immutable allocation snapshot per month and never moves money. See [Treasury](docs/TREASURY.md).


## Astra Cloud (Stage 4)

The cloud control plane is an optional deployment profile. Install with `pip install ".[cloud]"` and configure PostgreSQL plus the environment variables documented in [docs/CLOUD_HOSTING.md](docs/CLOUD_HOSTING.md). The local `astra-api` server remains loopback-only; do not expose it publicly. The cloud service is a separate entry point (`astra-cloud`) and serves the cloud landing page, order configurator, customer/admin panel and authenticated cloud API from one origin. The desktop app includes an Astra Cloud tab for login and order sync. Remote model inference and job execution remain disabled.


## Order alerts and moneybox boundaries

The desktop app checks the local order database every 10 seconds and shows a deduplicated alert for newly received orders. The first run records existing requests without generating a flood of historical alerts. This works only while Astra Desktop and the loopback-only local intake server are running on the same PC. It does not make the storefront reachable from the Internet.

The desktop moneybox remains a local income/expense ledger and profit-allocation planner; it does not hold or transfer funds. The cloud backend now contains a PayPal Sandbox checkout adapter with OAuth, idempotent order creation, official webhook verification and PostgreSQL settlement. It has not been connected to a PayPal account or tested against a live Sandbox account, and the backend is not deployed. Live payments remain disabled.


## Project treasury payment controls

The local payment-control core supports manual treasury planning; the cloud PostgreSQL payment ledger records PayPal receipts only after PayPal's authoritative webhook-verification endpoint confirms the event and the capture matches the stored request, provider order, amount and PLN currency. The PayPal Sandbox adapter is implemented and covered by mocked tests, but no account credentials are configured and no external Sandbox checkout has been exercised. Astra does not hold customer funds or initiate payouts. See [project treasury and payment readiness](docs/PROJECT_TREASURY_PAYMENTS.md).


## PayPal payment integration

The cloud backend includes a PayPal Sandbox adapter, admin quote-to-checkout flow, OAuth token handling, idempotent order creation, PayPal-authoritative webhook verification and PostgreSQL gross-revenue settlement. Automated tests use mocked provider responses; no external PayPal account has been connected. The separate cloud backend is not deployed and live payments remain disabled. A parent/legal guardian must handle account eligibility and legal/provider setup. See [project treasury and payment readiness](docs/PROJECT_TREASURY_PAYMENTS.md).


## Astra „Miasto” — katalog modułów

Aktualny, jawny stan 14 obszarów produktu i ich ograniczenia opisuje [`docs/MODULE_CATALOG.md`](docs/MODULE_CATALOG.md); roadmapa realizacji znajduje się w [`docs/ROADMAP.md`](docs/ROADMAP.md). W CLI użyj `/modules`. Statusy są informacyjne i nie aktywują usług, modeli ani płatności.


## Pamięć lokalna

Pamięć sesji w RAM i jawna pamięć projektowa SQLite są opisane w [`docs/MEMORY.md`](docs/MEMORY.md). Rozmowy nie są zapisywane automatycznie; wyszukiwanie jest deterministyczne, a embeddingi pozostają wyłączone.


## Agenci i narzędzia

Rejestr ról agentów i stany ich dostępności opisuje [`docs/AGENTS.md`](docs/AGENTS.md), a wspólny rejestr i kontrakty narzędzi — [`docs/TOOLS.md`](docs/TOOLS.md). Role specjalistyczne są domyślnie planowane przy niekonfigurowanym modelu; po skonfigurowaniu istniejącego modelu można je jawnie włączyć. `run_python` nie jest wystawione modelowi.


## Core internals

- [Event bus contract](docs/EVENT_BUS.md)
- [Error handling contract](docs/ERROR_HANDLING.md)
- [Agent registry](docs/AGENTS.md)


### Parallel specialist orchestration

Astra can run up to three independent specialist roles concurrently with `/orchestrate-parallel analyst,reviewer,tester | task`. Enable each specialist first with `/agent-enable <role>`. Parallel specialists receive no workspace tools, cannot recursively delegate, and return bounded results in the requested role order. The existing `/orchestrate` command remains sequential. Run history and per-role checkpoints are stored locally in the existing SQLite database; `/orchestrations` lists metadata and `/orchestration-resume <id>` retries only unfinished tool-free specialist roles. Remote model use remains disabled unless the AI Gateway is explicitly configured.


## Reproducible Product Factory demo

Build a fictional customer demo through the actual Product Factory pipeline (static HTML QA, ZIP v2 and manifest verification):

```bash
python scripts/build_demo_product.py --output dist/astra-demo-product.zip
```

The command creates a local ZIP only; it does not publish a site, send a proposal or contact a customer. Internal service scopes and estimate caveats are documented in [docs/COMMERCIAL_PACKAGES.md](docs/COMMERCIAL_PACKAGES.md).


## Static application generation

`BusinessPipeline.build_static_application(product_id, specification)` generates a deterministic offline static application with 1–8 navigable views, bounded sections and bullet lists. The schema-v1 manifest and limits are implemented in `business/static_application.py`. The generated `index.html` is checked by the existing static HTML QA; `assets/application-manifest.json` records generator version and SHA-256 digests and is included in ZIP v2 handover packages. The generator does not execute user HTML/JavaScript, load remote assets, create forms, persist customer data, or deploy/publish the result. It is not a dynamic backend or a payment-enabled store.


Generate a static application from a local JSON manifest stored inside the workspace with `/product-application <product_id> | <manifest.json>`. The manifest is read with a 64 KiB bounded workspace file reader; it is never uploaded or executed. See [the schema and example](docs/STATIC_APPLICATION_MANIFEST.md) for all fields, limits and safety constraints.


## Proposal review and scope revisions

- `/proposal-decide <id> | approve` or `reject` requires the exact local confirmation `APPROVE` or `REJECT` and records an append-only decision with SHA-256 hashes of the proposal and accepted scope.
- `/proposal-revise <id> | <title> | <scope> | <deliverables> | <price_minor> | <currency> | <change_summary>` creates a new draft linked to a verified approved proposal; the prior proposal is never overwritten.
- `/proposal-history <id>` verifies the stored decision snapshot and lists scope revisions.

These are local owner-review records, not customer signatures, proof of external customer acceptance, or an automated contract workflow. Offers are not sent automatically.


## Final audit checkpoint

See [the verified 2026-12-28 final audit](docs/FINAL_AUDIT_2026-12-28.md) for exact local test results, CI state, tracker calculation and outstanding owner/platform gates. The project is not approved for public customer data.

## Owner acceptance and recovery checklist

Before enabling public customer workflows, follow [the owner acceptance checklist](docs/OWNER_ACCEPTANCE.md). It documents PC acceptance, local and PostgreSQL backup/restore rehearsals, sandbox limitations, required legal/privacy operator information and the evidence to record. CI success alone does not approve production use.



## Project completion tracker

The active project tracker is [18 complete stages](docs/WORKSTREAMS_18.md). The former 54-substep tracker is preserved as [historical archive](docs/WORKSTREAMS_18_ARCHIVE_54.md). The historical 92.6% figure belongs only to that retired checklist and is not the current whole-project completion percentage. No new aggregate percentage is published until stage scope and weighting are evidence-based. Astra is not approved for public customer data; owner acceptance, recovery drills, legal/privacy readiness and production authorization remain separate gates.


## Project completion protocol

The active autonomous completion and verification protocol is documented in [docs/MASTER_AUTONOMOUS_COMPLETION_PROMPT.md](docs/MASTER_AUTONOMOUS_COMPLETION_PROMPT.md). It governs work on the 18-stage tracker and does not authorize production deployment, paid activation, live payments or PR merges.


## Autonomous code completion protocol

The active code-only completion and verification protocol is [MASTER_CODE_COMPLETION_PROMPT.md](docs/MASTER_CODE_COMPLETION_PROMPT.md). It separates independently executable code work from owner-gated acceptance and production actions; it does not authorize merges, deployments, payments or live customer communication.

## Autonomous Goal Completion (implementation in progress)

The design and acceptance gates for Astra's persistent goal → plan → execute → verify → repair → resume loop are tracked in [docs/AUTONOMOUS_GOAL_MODE.md](docs/AUTONOMOUS_GOAL_MODE.md). This is not yet a shipped runtime feature; the implementation branch is `feature/autonomous-goal-completion`.
