# Astra AI — Project State

Updated: 2026-12-15

## Repository rules
- Repository: `Shvvit/ai-agent`
- Single working branch: `work/pc-first-no-model`
- `master` is unchanged; do not merge without separate user approval.
- Stage 1 is one indivisible scope: implement the entire agreed scope, then perform one final integrated verification and one report. No sub-stages.
- PC-first/local-first; zero local inference and zero Ollama.
- API models are disabled by default. No spending, publishing, outreach, production deployment or financial transactions without separate approval.
- Personal API budget target: 30 PLN/month; users may configure their own limit.

## Stage 1 requested scope
Complete remote model connector with spending guard; managed computer access and system isolation; persistent automation; product creation/delivery; customer acquisition; integrated modules; security, failure and performance verification.

## Implemented in current code head
- Offline-first CLI, task engine, SQLite task persistence, atomic task claiming and startup crash recovery.
- Local project metadata and project-scoped text memory.
- Informational append-only finance ledger.
- One-use action-bound approvals.
- Remote OpenAI-compatible HTTPS client with function calling for workspace file tools. It is selected only when `AI_ENABLED=true`.
- Persistent monthly pre-request budget reservations, provider usage reconciliation, conservative charging on unknown outcomes, and atomic cross-instance reservations.
- Persistent SQLite scheduler with transactional cross-process leases, expired-lease crash recovery, bounded exponential retry backoff and schema migration for existing databases. Added standalone cross-platform `astra-worker` process with graceful signal shutdown; scheduled tasks continue independently of the interactive CLI while the worker is running.
- Python validation no longer executes generated scripts: it performs bounded syntax parsing only. Actual Python execution requires explicit typed CLI confirmation and a one-use approval, then Linux bubblewrap/prlimit sandbox; unsupported hosts fail closed.
- Local CRM lead tracker and proposal-draft generator linked to leads; drafts include scope, deliverables, price, currency and expiry. CRM and product inputs are type-checked and size-bounded; CTA links accept only valid HTTPS URLs without embedded credentials or same-page anchors. No scraping or outbound communication; proposals are never sent automatically.
- Product lifecycle with scoped/building/QA/ready/delivered states, generated static HTML landing page, safe HTML escaping, safe CTA validation, workspace artifact checks, QA evidence and explicit delivery approval.
- Linux managed Python execution requires one-use approval, bubblewrap namespaces, network isolation, read-only OS mounts, writable workspace, prlimit CPU/address-space/process/file bounds and timeout. No plain subprocess fallback.
- Hash-chained SQLite audit log with normalized credential-field redaction, bounded audit payloads, append-only SQL guards, tail-truncation detection and task lifecycle events.
- SQLite online backup utility with integrity checks and atomic restore; CLI exposes `/backup` and `/audit`.
- Deterministic end-to-end offline integration test covering scheduler worker → agent engine → workspace file → CRM/proposal → product lifecycle → audit log → SQLite backup/restore.

## Product quality gate
- Static HTML artifacts receive deterministic checks before a product can enter `ready`: size/UTF-8 bounds, HTML5 doctype, document landmarks, non-empty title/heading, viewport and charset metadata, document language, heading hierarchy, image alt text, unique IDs, safe URL attributes, safe target-blank links, and rejection of scripts/embedded active content/inline event handlers/unsafe CSS URL patterns. Manual QA notes alone cannot bypass this gate.

## Scheduler lease hardening (pending CI verification)
- Added heartbeat-based lease renewal and per-claim fencing tokens. Stale workers cannot overwrite a newer worker's completion or failure state. Delivery remains at-least-once and side-effect handlers must remain idempotent.
- Static HTML artifacts now receive deterministic automated checks before a product can enter `ready`: size/UTF-8 bounds, HTML5 doctype, required document landmarks, non-empty title/heading, viewport metadata, links, and rejection of scripts/embedded active content/inline event handlers/unsafe link destinations. Manual QA notes alone cannot bypass this gate.

## Latest verified test run
- Code head tested: `50f87b99b2d055b183b588b8d304b18dd3ad568a` (GitHub Actions run #349).
- Ubuntu + Python 3.12: 92 passed.
- Ubuntu + Python 3.13: 92 passed.
- Windows + Python 3.12: 91 passed, 1 skipped (Linux-only sandbox test).
- Windows + Python 3.13: 91 passed, 1 skipped (Linux-only sandbox test).
- All four CI matrix jobs succeeded.

## Important limits — Stage 1 is NOT complete
- Local API budget is a pre-request guard based on manually configured token prices and USD/PLN rate. It cannot guarantee the provider's final invoice if prices, tokenizer estimates, exchange rates or provider reporting differ. No provider-side account spending cap is configured. A provider-reported overrun is recorded truthfully and blocks later requests; it cannot reverse a charge already made.
- The model connector is disabled by default and has not been tested with a live paid provider. No credentials were added.
- OS sandbox execution is Linux-only and fails closed unless both bubblewrap and prlimit are installed. Windows/macOS desktop isolation is not implemented. Python syntax checks do not constitute runtime tests; explicit execution is unavailable on unsupported hosts.
- Full GUI control, browser automation, device control, cross-platform sandboxing and OS-level policy management are not implemented.
- Scheduler is polling-based. The standalone `astra-worker` runs independently of the interactive CLI on Windows/Linux/macOS while its process is alive. Automatic OS service registration is not performed. Delivery is at-least-once, so handlers with external side effects must be idempotent.
- Product builder currently generates static HTML landing pages, not arbitrary full-stack applications. QA evidence is recorded, but there is no automated cross-browser/accessibility test suite or production publisher.
- CRM stores manually entered leads and generates reviewable proposal drafts. It does not discover prospects, scrape personal data, send offers or contact customers.
- No production API server, multi-user authentication/authorization or production deployment is enabled.
- Backups and audit logs are implemented but need operational restore drills and off-device backup configuration.
- Adversarial security, fault-injection, full end-to-end integration, Windows PC runtime and quantitative performance/resource benchmarks remain to be verified.

Do not mark Stage 1 complete until the full requested scope is implemented and these limitations are resolved or explicitly accepted by the user. Do not start Stage 2 automatically.
