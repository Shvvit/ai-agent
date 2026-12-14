# Astra AI — Project State

Updated: 2026-12-15

## Repository rules

- Repository: `Shvvit/ai-agent`
- Single working branch: `work/pc-first-no-model`
- Never modify or merge into `master` without separate approval.
- Stage 1 is one indivisible scope: implementation first, then one final integrated test cycle and one report. No sub-stages.
- PC-first/local-first; zero local inference and zero Ollama.
- API models remain disabled by default. No spending, publishing, outreach, production deployment or financial transactions without separate approval.
- Target personal API budget: 30 PLN/month; users may configure their own limit.

## Stage 1 requested scope

A complete model connector with a hard budget; computer management and system isolation; persistent automation scheduler; product creation/delivery; customer/lead acquisition workflow; integrated modules; security, failure and performance testing.

## Implemented in the working branch

- Offline-first CLI, task engine, SQLite task persistence, atomic task claiming and startup recovery.
- SQLite project metadata and project-scoped text memory.
- Informational append-only finance ledger.
- One-use action-bound approvals.
- Remote OpenAI-compatible HTTPS client, integrated as the default agent model only when `AI_ENABLED=true`.
- Persistent monthly pre-request budget reservations, provider usage reconciliation, conservative charging on unknown outcomes, and local hard-stop before requests.
- Persistent polling scheduler, bounded due-job execution and recorded handler errors.
- Local CRM lead pipeline; no email, messaging, scraping or outbound contact.
- Product workflow with scoped/building/QA/ready/delivered states, generated static-site artifact, QA evidence requirement and explicit delivery approval.
- Linux managed Python execution requires one-use approval, bubblewrap namespaces, network isolation, read-only OS mounts, writable workspace only, prlimit CPU/address-space/process/file/output bounds and timeout. No plain subprocess fallback.
- CLI commands for budget, schedules, leads and products.
- Documentation and tests for the new functionality.

## Important limits — Stage 1 is NOT complete

- The local budget is a pre-request guard based on manually configured token prices and USD/PLN rate. It cannot guarantee the provider's final invoice if prices, tokenizer estimates, exchange rates or provider reporting differ. No provider-side account spending cap is configured. A provider-reported overrun is recorded truthfully and blocks later requests; it cannot reverse a charge already made.
- The model connector is disabled by default and has not been tested with a live paid provider. No credentials were added.
- OS sandbox execution is Linux-only and fails closed unless both bubblewrap and prlimit are installed. Windows desktop isolation is not implemented.
- Full GUI control, browser automation, device control, cross-platform sandboxing and OS-level policy management are not implemented.
- The scheduler is polling-based and runs while the Astra CLI process is active; it is not a Windows service or background daemon.
- The product builder currently generates a safe static HTML landing page, not arbitrary full-stack applications. QA is recorded but not yet an automated cross-browser or accessibility test suite.
- CRM is a local lead tracker. It does not discover prospects, scrape personal data, send offers, or contact customers.
- No production API server, multi-user authentication/authorization, automatic backup/restore, or production deployment is enabled.
- Full integration, adversarial security, fault-injection, Windows PC and performance benchmarks remain to be verified.

## Verification

A new CI run must be triggered against the commit containing this scope. Earlier CI success for previous commits is not evidence for the current head. Stage 1 remains open until the latest full matrix passes and all stated limitations in the requested scope are resolved or explicitly accepted by the user.
