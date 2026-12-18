# Stage 3 — acceptance and operating boundaries

## Implemented and CI-verified

- Local desktop agent shell and business workflow integration.
- Persistent scheduler worker starts with Astra Desktop and stops gracefully on close; standalone `astra-worker` remains available.
- Local treasury with editable net-profit split: owner 60%, reserve 15%, growth/server 15%, operations 10%. Historical monthly allocations are immutable. No transfers are initiated.
- Safe workspace tools: bounded directory listing, secret/database path denial, read/write, Python syntax-only validation and static HTML QA.
- AgentEngine automatically verifies HTML deliverables and may request bounded repairs from the same configured model.
- Existing CRM, proposals, product pipeline, order intake, backup/restore and Windows installer remain part of the application.

## Automated verification

The exact code head `e0b2cb0a3f7efeadc17a2e8221962be8c132c778` passed:
- Ubuntu Python 3.12/3.13: 430 tests passed per run.
- Windows Python 3.12/3.13: 426 passed, 4 skipped per run.
- macOS Python 3.12/3.13: 428 passed, 2 skipped per run.
- Windows installer verification, build and smoke test passed.

Run IDs and artifact checksum are recorded in `PROJECT_STATE.md`.

## Manual PC acceptance — still required

- [ ] Install the generated Windows installer on the target PC.
- [ ] Launch Astra Desktop and verify that the interface opens without errors.
- [ ] Confirm the Skarbonka tab shows PLN, accepts income/expense records and previews the editable split.
- [ ] Schedule an offline CSV report, leave Desktop open, and verify that the background worker completes it.
- [ ] Close Desktop during an active task and verify graceful shutdown/recovery behavior.
- [ ] Verify workspace secret-path denial with representative test files; do not put real API keys in the workspace.
- [ ] Create a sample HTML deliverable and confirm static quality validation and repair behavior through a configured test agent.
- [ ] Verify backup and restore using a disposable test database.

## Important limits

- AI API calls remain disabled by default. Without an authorized remote model configuration, the agent cannot perform generative reasoning or autonomously produce custom client work. No local inference or Ollama is used.
- Desktop background automation runs only while the PC and Astra Desktop are running. Hosted 24/7 operation belongs to Stage 4.
- No payment, bank transfer, outbound offer, production deployment or API purchase is performed automatically.
- Passing CI does not guarantee revenue. Customer acquisition, pricing, delivery quality and legal/tax compliance must be validated before launch.

Stage 4 (hosting, storefront/customer interface and client acquisition) must not start until separately requested.
