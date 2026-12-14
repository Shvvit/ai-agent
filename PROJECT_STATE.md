# Astra AI — Project State

Updated: 2026-12-15

## Repository and operating rules

- Repository: `Shvvit/ai-agent`
- Working branch: `work/pc-first-no-model` (single branch for all stages)
- Base branch: `master`; no merge or production deployment is authorized.
- Stage 1 is one complete, indivisible stage. Its scope is not split into sub-stages or accepted incrementally.
- PC-first/local-first; zero local inference and zero Ollama.
- Model API calls remain disabled until model configuration, credentials, usage accounting and a hard budget stop are implemented and explicitly activated.
- Personal API budget target: 30 PLN/month, hard stop, no auto top-up. Other users can configure their own limit.
- No spending, purchases, publishing, outreach, financial transactions or external transfer of private data without separate approval.

## Stage 1 — complete integrated scope

Core runtime; remote model/API integration with usage controls; managed computer access; projects, memory, tasks and automations; product/service creation workflows; business, finance and server-fund tracking.

Stage 1 is not complete until the integrated capabilities, security controls, documentation and tests are complete. A passing subset of tests is not acceptance of the stage.

## Implemented

- Offline-first CLI and package metadata; default model raises a clear not-configured error and makes no network calls.
- HTTPS-only remote-provider configuration scaffolding.
- CPU, memory and disk diagnostics; rotating logs with common API-key redaction.
- Workspace path validation against absolute paths, traversal, null bytes and symlink traversal.
- SQLite task lifecycle persistence and AgentEngine integration.
- Atomic oldest-first task claiming, attempt tracking and recovery of interrupted running tasks.
- AgentEngine now invokes interrupted-task recovery during initialization.
- SQLite project metadata and project-scoped explicit text memory with indexed project/time lookup and delete.
- Append-only finance ledger using integer minor currency units, currency-separated summaries and validation. It records entries only and cannot execute transfers.
- One-use, short-lived, action-bound in-memory approvals.
- Deny-by-default managed Python runner requiring an approval token, workspace confinement, isolated Python mode, timeout, minimal environment and bounded output.
- Architecture and security documentation.
- CI workflow matrix updated for Python 3.12/3.13 on Linux and Windows; pytest asyncio fixture scope made explicit.

## Latest implementation commit

- `95f27fd3bbcebab536b37abb1b10d2f38303cd99`
- Added project memory, finance ledger, approval manager and managed Python executor; added corresponding tests.
- Wired task recovery into AgentEngine startup.
- The latest known CI run #202 (Python 3.12 and 3.13, 30 tests each) completed successfully against the PR merge ref created before this implementation commit. It is not evidence for the latest branch head.
- A fresh CI run on the latest branch head is required after the workflow/documentation update.

## Known limitations — Stage 1 remains open

- No remote model connector with robust pre-request budget reservation, provider usage reconciliation, monthly reset and hard-stop tests is integrated. API remains disabled.
- Managed Python execution is not an OS/container security boundary and must not run untrusted code. OS-level sandboxing and resource isolation remain required before autonomous execution of arbitrary code.
- No GUI automation or unrestricted desktop control is implemented.
- Project memory is plain SQLite text search, not semantic retrieval; this is intentional until an API embedding service is approved.
- No complete automation scheduler, mission orchestration, product delivery pipeline, client acquisition workflow or costed product-quality verification is implemented.
- Finance ledger is informational only; no bank integrations, invoicing, payments or automatic server-fund transfers.
- No production API server, multi-user authentication/authorization, backup/restore verification or Windows desktop end-to-end test has been completed.

## Verification still required

- Fresh full CI for latest branch head on Python 3.12 and 3.13 on Linux and Windows.
- Fault-injection, concurrency, security, path/symlink race, permission, timeout and output-limit tests.
- End-to-end tests across CLI, engine, task recovery, projects/memory and finance.
- Windows PC installation/runtime checks and resource/performance measurements.
- Complete documentation, backup/restore and recovery validation.

Do not mark Stage 1 complete until the entire integrated scope is implemented and the final full test matrix passes. Keep `master` unchanged.
