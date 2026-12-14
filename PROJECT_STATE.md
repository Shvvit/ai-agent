# Astra AI — Project State

Updated: 2026-12-14

## Repository and branch

- Repository: `Shvvit/ai-agent`
- Base branch: `master`
- Working branch: `work/pc-first-no-model`
- `master` has not been modified or merged.
- Active development remains on the single working branch.

## Product direction and constraints

- PC-first and local-first wherever practical.
- No local inference, Ollama, downloaded model weights, or extra AI models/agents at this stage.
- The no-model mode must make zero model API calls.
- A remote provider is planned, initially OpenRouter, but must remain inactive until model ID, credentials, usage accounting and a hard budget stop are configured and explicitly approved.
- Personal API budget target: 30 PLN/month, with a hard stop and no automatic top-ups. Other users must be able to set their own limits.
- No spending, subscriptions, purchases, customer outreach, publishing, external data transfer or financial actions without explicit approval.
- Local tools must be permission-controlled and confined to the configured workspace.
- Never claim completion without recorded test evidence.
- Draft checkpoint: [PR #3](https://github.com/Shvvit/ai-agent/pull/3), intentionally not merged.

## Stage 1 — single integrated scope

1. Core runtime and offline foundation.
2. Chat and remote API model integration with usage controls.
3. Managed computer access.
4. Projects, memory, tasks and automations.
5. Product and service creation workflows.
6. Business, finance and server-fund tracking.

Stage 1 is one complete stage, not six independently accepted stages. It is not complete until all capabilities are implemented, integrated, documented and tested.

## Implemented on the working branch

- Removed the Ollama package dependency and local inference path.
- Added Astra package metadata and the `astra` CLI entry point.
- Added validated HTTPS remote-provider configuration, while keeping the default model explicitly unconfigured/offline.
- Added CLI commands: `/help`, `/status`, `/health`, `/tasks`, `/clear`, `/exit`.
- Added local CPU, memory and disk diagnostics and rotating logs with common API-secret redaction.
- Added shared Windows/POSIX workspace path validation for file access and Python test execution.
- Added regression coverage for absolute paths, null bytes and Windows-style traversal.
- Added persistent SQLite task records, lifecycle transitions, timestamps and attempt counts.
- Integrated task persistence into `AgentEngine`; model-unavailable failures are recorded.
- Added atomic oldest-first task claiming and a recovery method for tasks left in `running` state after a process interruption; wiring recovery into application startup is still pending.
- Added concurrency and recovery tests for the task store.
- Added GitHub Actions tests for Python 3.12 and 3.13.
- Updated README and added a secret-free `.env.example`.

## Latest change

- Commit: `5ce4c25d93f9e7e2e08e3595858af437ed8695b8`
- Added `TaskStore.claim_next()` with a transaction-protected conditional update, oldest-first ordering and attempt counting.
- Added `TaskStore.recover_interrupted_tasks()` to requeue work left running after an interrupted process; automatic invocation during startup remains to be wired.
- Added tests for queue ordering, recovery and concurrent worker claiming.
- Isolated local test run for the new queue/recovery tests: 3 passed.
- The latest recorded GitHub Actions success (run #196) checked the PR merge ref before the new commit was incorporated; it is not evidence that commit `5ce4c25` passed CI. A fresh CI result for the latest branch head remains required.

## Verification status

- Previous GitHub Actions run #195: Python 3.12 and 3.13 passed 27 tests each on the earlier branch head.
- New queue/recovery tests passed in an isolated local pytest run: 3 passed.
- No full test suite has yet been confirmed against the latest branch head.
- The latest branch head has not yet been verified by a fresh CI run.
- Windows/PC runtime, performance, security and compatibility checks have not been completed.
- No model API connector is active; no model API calls have been made.

## Remaining work before Stage 1 can be accepted

- Complete Core runtime recovery, lifecycle, graceful shutdown, structured configuration and full regression/security coverage.
- Implement the remote API connector, model selection, request/response validation, usage accounting and enforceable hard budget limits, remaining disabled until explicit activation approval.
- Implement managed computer access with explicit permissions, sandboxing, approvals and audit records.
- Implement project-scoped memory, task/automation scheduling and restart-safe mission recovery.
- Implement verifiable website/app/automation delivery workflows with test reports and cost estimates.
- Implement transparent income/expense/profit/server-fund ledgers without executing financial transactions.
- Complete integrated tests, security tests, fault-injection tests, compatibility checks, resource/performance checks, documentation and fresh CI on the latest head.

Do not mark Stage 1 complete until every item above is addressed or explicitly documented as an intentionally deferred, non-blocking capability, and the final integrated test suite passes.
