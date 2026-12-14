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

## Stage 1 scope

1.1 Core runtime and offline foundation.
1.2 Chat and remote API model integration with usage controls.
1.3 Managed computer access.
1.4 Projects, memory, tasks and automations.
1.5 Product and service creation workflows.
1.6 Business & Finance and server fund.

The six sub-stages form one overall Stage 1. Stage 1 is not complete until integration and final tests pass.

## Verified work on this branch

- Created branch `work/pc-first-no-model` from `master`.
- Removed the Ollama package dependency from `pyproject.toml`.
- Changed package metadata to Astra AI and added the `astra` CLI entry point.
- Replaced Ollama-specific configuration with validation for a future HTTPS remote API provider.
- Replaced the default Ollama model with an explicit unconfigured/offline model that raises a clear error and performs no network request.
- Added offline CLI commands: `/help`, `/status`, `/clear`, `/exit`.
- Updated README with PC-first setup and no-model rules.

## Not yet verified

- Python test suite has not yet been executed against this GitHub branch.
- Runtime installation has not been tested on the user's PC.
- No remote API connector exists or is active yet.
- Core background service, persistent task queue, database, permissions, GUI, finance and product workflows remain to be implemented.

## Next tasks

1. Add automated tests for the no-model state and configuration validation.
2. Run the repository test suite in GitHub Actions and inspect its logs.
3. Continue Stage 1.1: durable local state, structured settings, logging, health/status and task lifecycle.
4. Implement the remote API connector only when the user explicitly chooses to fund and configure it.
