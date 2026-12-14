# Astra AI — Project State

Updated: 2026-12-14

## Repository and branch

- Repository: `Shvvit/ai-agent`
- Base branch: `master`
- Working branch: `work/pc-first-no-model`
- Main branch has not been modified.
- Work is being performed through commits on the dedicated feature branch.

## Product direction

Build Astra AI on the user's PC first. The first operating collaboration is the user and ChatGPT; do not add extra AI models/agents or paid services at the start. The system should eventually help produce legitimate paid services and products. Only after real income is earned and costs are covered should additional models/specialists and a dedicated server be considered.

## Non-negotiable constraints

- No local inference, Ollama, or downloaded model weights.
- Current phase has no configured AI model and must make zero model API calls.
- Initial remote model is planned through OpenRouter; the exact model ID and availability must be verified before activation.
- Personal API budget target: 30 PLN/month, with a hard stop and no automatic top-ups.
- No spending, subscriptions, purchases, customer outreach, publishing, external data transfer or financial actions without explicit approval.
- Keep local tools and data on the PC, with workspace boundaries and explicit permissions.
- Never claim a test or feature is complete without recorded evidence.
- Draft review checkpoint: [PR #3](https://github.com/Shvvit/ai-agent/pull/3), intentionally not mergeable/merged.

## Stage 1 scope

1.1 Core runtime and offline foundation.
1.2 Chat and remote API model integration with usage controls.
1.3 Managed computer access.
1.4 Projects, memory, tasks and automations.
1.5 Product and service creation workflows.
1.6 Business & Finance and server fund.

The six sub-stages form one overall Stage 1. Stage 1 is not complete until integration and final tests pass.

## Verified changes present on this branch

- Created branch `work/pc-first-no-model` from `master`; main branch remains untouched.
- Removed the Ollama package dependency and all previously identified Ollama-specific model usage.
- Changed package metadata to Astra AI and added the `astra` CLI entry point.
- Added validated configuration for a future HTTPS remote API provider.
- Added an explicit unconfigured/offline model. It raises a clear error and performs no network request.
- Added CLI commands: `/help`, `/status`, `/health`, `/tasks`, `/clear`, `/exit`.
- Added local resource diagnostics (CPU, memory and disk) and rotating logs with common API-key redaction.
- Added shared cross-platform path validation for Windows and POSIX syntax; file access and Python test execution now use the same guard.
- Added explicit tests for Windows absolute paths, null-byte paths and Windows-style traversal.
- Added a SQLite task store with persistent task records, lifecycle states, transition validation, timestamps and attempt counts.
- Integrated task persistence into `AgentEngine`; model-unavailable failures are recorded instead of silently lost.
- Added tests for offline configuration and task persistence/lifecycle.
- Added a GitHub Actions workflow for Python 3.12 and 3.13.
- Updated README and added `.env.example` without secrets.

## Verification status

- GitHub compare confirms the working branch is ahead of `master` and has no commits behind it.
- GitHub Actions run #186 executed on Python 3.12 and 3.13. Both jobs installed dependencies successfully, then reported the same existing cross-platform path traversal failure: a Windows-style `..\\outside.txt` path was not blocked on Linux.
- That defect was corrected in `tools/path_security.py`, and `FileManager` plus `TestRunner` now share the cross-platform validator. Additional regression tests were added.
- A new CI run against the corrected head has not yet been obtained. Therefore the corrected test suite is **not yet verified as passing**.
- Python installation and runtime have not been tested on the user's PC.
- No remote API connector exists or is active yet; no model API calls have been made.

## Remaining Stage 1 work

1.1 Finish Core: structured configuration, durable queue recovery, atomic worker claiming, safe shutdown and re-run CI against the latest branch head.
1.2 Implement remote API chat, model selection, usage accounting and hard budget enforcement only after explicit funding/configuration.
1.3 Build managed PC access with permissions, sandboxing and approvals.
1.4 Build projects, memory, automations and mission recovery.
1.5 Build repeatable website/app/automation delivery workflows with test reports and cost estimates.
1.6 Build transparent revenue, expense, profitability and server-fund tracking.

Do not mark Stage 1 complete until all six sub-stages are integrated and the final test suite passes.
