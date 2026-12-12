# Autonomous Work Engine (AWE)

AWE is a persistent, bounded execution layer for tasks delegated by an AI planner. ChatGPT is the planner/interface; AWE is the durable queue and worker. AWE can resume queued work after a worker crash. It does not keep a ChatGPT conversation alive or automatically create a new chat.

## Architecture

- Planner: turns goals into small, verifiable tasks.
- Project registry: maps stable project IDs to approved workspace directories.
- Queue: SQLite in WAL mode, atomic claims, leases, bounded retries, checkpoints.
- Worker: invokes argument arrays with shell disabled and an executable allowlist.
- Verifier: records exit codes and test output.
- Recovery: expired leases return to the queue; attempts remain bounded.
- Circuit breaker: repeated identical failures pause the engine.
- Handoff: exports task state and a ready-to-paste continuation instruction for a new chat.

## Safety defaults

1. Default three attempts; maximum ten.
2. Default ten-minute command timeout; maximum one hour.
3. Default ten tasks per worker run; maximum one hundred.
4. Only allowlisted executable names; subprocess uses shell=False.
5. Project paths must resolve inside the workspace.
6. Child processes receive a minimal environment, not all secrets.
7. No automatic publishing, merging, deleting, purchasing, or account/security changes.
8. Three identical consecutive failure fingerprints pause the engine.
9. Review logs before manually resuming.
10. Use a dedicated branch and require CI before merge.

## Commands

```bash
python -m awe.cli add --project ./project --title "Run tests" --command '["python","-m","pytest","-q"]'
python -m awe.cli list
python -m awe.cli run --max-tasks 10
python -m awe.cli pause
python -m awe.cli resume
```

The SQLite database should live on durable storage. Do not rely on ephemeral GitHub Actions runner disks for persistent state. Back up the database and use Git commits for source changes.

## Context handoff

Before a conversation ends, export the current queue and decisions to a handoff file. The file includes current task statuses and the next safe action. The user must open a new ChatGPT conversation and provide the handoff; the platform does not expose an API for this engine to create or switch chats automatically.

## Deployment phases

- Phase 1: local worker, SQLite, tests, CI.
- Phase 2: project registry for OS, YouTube, and AI-agent repositories.
- Phase 3: LLM planner adapter (Ollama/OpenRouter) with strict task schema and cost budgets.
- Phase 4: persistent remote worker host. GitHub Actions is CI, not an always-on daemon.
- Phase 5: dashboard, notifications, health checks and controlled scheduling.

AWE is not considered production-ready until tests pass in CI, recovery is verified on a real runner, and an operator has configured durable storage.
