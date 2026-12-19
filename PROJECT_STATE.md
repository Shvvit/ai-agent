# Astra AI — Project State

## 2026-12-19 — Agent and tool registry foundation
- Added `AgentManager`, `AgentInfo` and fail-closed errors. General agent and planner are disabled when `UnconfiguredModel` is active; specialist roles are registered as `planned`.
- Added `ToolRegistry`/`ToolSpec` as the single source of callable schemas. `BaseAgent` consumes its definitions; `ToolExecutor` checks registered/enabled tools, required/extra arguments, types and numeric bounds. `run_python` is blocked from agent tool dispatch.
- Added tests for registry lifecycle, disabled model, specialist-role denial, invalid input, schema mutation and tool-dispatch failures.
- Local Python 3.13 full suite: 578 passed, 9 skipped, 0 failed; compileall passed. CI for this commit is pending.
- Tool risk labels are descriptive metadata; they are not yet a complete per-user approval/permission system. Specialist agent implementations and multi-agent orchestration remain outstanding.


## 2026-12-19 — Local memory subsystem foundation
- Implemented `ShortTermMemory` as bounded process-local RAM storage and `LongTermMemory` as explicit project-scoped persistence through the existing SQLite `WorkspaceStore`.
- Added `MemoryManager`, deterministic `MemoryIndex`/ranking, project-scoped delete, strict byte/JSON bounds and fail-closed embeddings API. No automatic conversation persistence, model inference, network access or vector database was added.
- Added `docs/MEMORY.md`; updated module catalog, architecture and README. Memory remains partial because persistent TTL/retention, consent workflows and automatic project-level access policy are not implemented.
- Local Python 3.13 verification: 563 passed, 9 skipped, 0 failed; compileall passed. CI for the memory commit is pending.


## 2026-12-19 — Astra 14-area catalog and roadmap baseline (latest change)
- Repository: `Shvvit/ai-agent`; shared branch: `work/pc-first-no-model`; `master` unchanged. Source snapshot used: `3004479b6c6b831a5343e2f263d5e4afa5fd1cde`.
- Added `core/module_catalog.py`: immutable catalog of the 14 agreed areas with readiness states, current capabilities, known gaps and dependency/cycle validation. Added CLI `/modules`. The catalog is descriptive only and does not enable any service or feature.
- Added `docs/MODULE_CATALOG.md` and replaced the previously empty `docs/ROADMAP.md` with the full „Miasto” scope, dependencies, quality gates and legal/operational boundaries. Updated architecture and changelog.
- Local verification on Python 3.13: full suite 553 passed, 9 skipped, 0 failed; compileall passed. Focused catalog + CLI tests: 11 passed. GitHub Actions dla commita c2e160d zakończyły się sukcesem: Ubuntu 3.12/3.13 (553 passed, 9 skipped), Windows 3.12/3.13 (549 passed, 13 skipped), macOS 3.12/3.13 (551 passed, 11 skipped), PostgreSQL integration (9 passed), package smoke, pip-audit bez znanych podatności oraz Windows installer build/install/uninstall smoke.
- Audit found many zero-byte scaffold modules, notably most files under `memory/`, several specialist agent files and legacy `api/`, `config/`, `core/`, `models/`, `storage/` and `tools/` stubs. These are not treated as implemented functionality.
- The 14-area product stage is NOT COMPLETE. This change establishes truthful readiness visibility and a roadmap; remaining implementations, integration, adversarial testing, PC acceptance and restore rehearsal remain outstanding.
- `pip check` in the audit container reports an unrelated environment conflict: installed `moviepy 2.2.1` requires `pillow<12`, while the container has Pillow 12.3.0. The project's own declared runtime dependencies do not include either package. `pip-audit` is not installed in the audit container; CI dependency audit remains the authoritative dependency scan.


# Astra AI — Project State

## 2026-12-18 — Stripe Sandbox readiness (latest authoritative addendum)
- Shared repository branch: `work/pc-first-no-model`; `master` remains unchanged.
- Stripe Checkout code is implemented and automated tests pass, but the user's Stripe Sandbox account has NOT been connected: no test API key or webhook signing secret has been configured.
- The existing Render resource `Astra` is a Static Site rooted at `web` (https://astr-5fzi.onrender.com). It does not host `api.cloud_server:create_app()`.
- `render.yaml` describes a separate free Python Web Service `astra-cloud`, but no cloud backend service has been provisioned. Thus no public webhook endpoint exists and no end-to-end Checkout transaction has been tested.
- Added `docs/STRIPE_SANDBOX_SETUP.md` with the exact secret names, webhook endpoint/events, test checklist and deployment/legal boundaries. Updated `.env.example`, README and CHANGELOG.
- CI on commit `b95577de369a1d960765a852a729fb0181809727` completed successfully: Ubuntu/Windows Python 3.12/3.13 tests, PostgreSQL integration, package smoke tests and dependency audits; macOS Python 3.12/3.13 compatibility tests also succeeded.
- No live mode, real payments, payouts, paid resources, database provisioning, backend deployment, production release or master merge was performed.
- User is 13; parent/legal guardian must act as Stripe account representative and personally handle the legal, business, bank and provider verification arrangements.
- Remaining gate for a public Sandbox checkout: adult review and explicit authorization of a separate cloud backend deployment; provision PostgreSQL and backend environment secrets privately; configure the Sandbox webhook; execute and verify a full test checkout and replay/failure tests.
- Do not claim real payment acceptance, available balance, automatic hosting payment or project revenue. Stripe gross ledger records only verified gross receipts and is not net available cash.

## 2026-12-18 — Local order notification completion (CI verified on e420ed4ea03be88a85110165f66b3868df7f15db)
- Added a persistent desktop notification tracker for new orders in the local SQLite intake store. The first poll silently seeds existing records; new IDs trigger one alert and are deduplicated across restarts. Polling is every 10 seconds while Astra Desktop is open.
- Added focused tests for first-run behavior, one-time delivery, multiple orders and input validation. GitHub Actions passed on `e420ed4ea03be88a85110165f66b3868df7f15db`: Ubuntu Python 3.12/3.13 509 passed + 6 skipped each; Windows Python 3.12/3.13 505 passed + 10 skipped each; macOS Python 3.12/3.13 507 passed + 8 skipped each. Total: 3,042 passed, 48 skipped, 0 failed. PostgreSQL integration 6 passed; dependency audits found no known vulnerabilities; package smoke tests passed; Windows installer build and install/uninstall data-safety smoke test passed. Artifact `17267253390` (20,191,738 bytes; expires 2027-01-01).
- Existing finance ledger and TreasuryStore remain the moneybox: they record manually confirmed income/expenses and calculate profit allocations; they do not receive, hold or transfer funds.
- Local order intake remains loopback-only and is not reachable by Internet customers. No online order acceptance, payment processing, hosting, model API, deployment or customer outreach is claimed.
- No model means no autonomous natural-language reasoning or arbitrary code/site generation. Deterministic local modules remain available.
- The user-PC acceptance test, real incoming order test through an external network, real payment receipt and restore-from-backup rehearsal have not been performed. No public deployment or payment provider is configured.


Updated: 2026-12-18 (local order notifications and moneybox boundaries; hosting and AI intentionally excluded)

## CURRENT AUTHORITATIVE SNAPSHOT
- Repository: `Shvvit/ai-agent`; shared branch: `work/pc-first-no-model`; `master` unchanged.
- Latest verified code commit: `bae4d102ba76be7dd664e2069d093173af90a0a9`. It adds the project treasury payment-control foundation and desktop Skarbonka controls; local order notifications remain included.
- GitHub Actions passed on that exact code commit: Astra tests run `50393864765`, macOS compatibility run `50393864673`, Windows installer run `50393864663`.
- Test matrix: Ubuntu Python 3.12/3.13: 524 passed, 6 skipped each; Windows Python 3.12/3.13: 520 passed, 10 skipped each; macOS Python 3.12/3.13: 522 passed, 8 skipped each. Total: 3,132 passed, 48 skipped, 0 failed.
- PostgreSQL integration: 6 passed. Dependency audits completed successfully. Windows installer build and executable/install/uninstall data-safety smoke tests passed. Artifact: `17268289301` (20,204,759 bytes; expires 2027-01-01).
- An initial CI attempt on `6c6a0907a7b7416cacd7538f4b5e9075480aa555` exposed a test fixture that expected approval before checking file existence; corrected in `7688b821500003e62529879c15f05c63d41edff3`, then the complete matrix passed.
- One intermediate attempt, commit `02b8a280e4c3a6b6534c608af6082b4ad40a1804`, failed because a new test fixture contained literal backslash sequences rather than actual terminal control characters. The fixture was corrected in `7123cae0ff631762b2be2c9b6769d87502b3b67e`; the full CI matrix then passed. This intermediate failure is recorded rather than hidden.
- This work is limited to local, deterministic, non-AI product/business functionality. No model provider, API key, hosting service, deployment, paid service, external contact or financial transaction was activated.
- Existing CRM, proposals, product lifecycle, static QA, delivery packaging, finance ledger and TreasuryStore were inspected. Treasury is a local accounting planner, not a bank; default profit split remains 60/15/15/10. No real balance or revenue is assumed.
- Public site inquiry form remains a local/manual email handoff; it is not a server-side lead intake. The cloud API remains undeployed.
- Added a clearly fictional, responsive local-services website concept at `web/demo-firma.html`, linked from the portfolio as Concept 04. It is a reusable visual demonstration, not a build for the selected client or a real case study.
- Added `docs/CLIENT_DELIVERY_PLAYBOOK.md` documenting the selected opportunity, required discovery information, safe delivery sequence, minor/legal boundaries and technical limitations. No outreach, payment or production release was performed.
- Managed sandbox lifecycle now includes unique per-job directories, ownership markers, capacity limits, expiry cleanup, symlink/path validation and a least-privilege facade over Linux bubblewrap/prlimit execution. It requires explicit read/write/subprocess capabilities and one-use approval; network and host-level capabilities are rejected.
- Remaining non-hosting/non-AI gaps include real browser automation, full GUI control, Windows/macOS OS-enforced code sandboxing, user-PC acceptance, backup/restore rehearsal, browser E2E and additional adversarial/resource testing. These are not claimed complete.
- No local runtime test on the user's PC has been performed. CI success does not replace physical-PC acceptance or live browser testing.

## 2026-12-18 — Managed sandbox lifecycle implementation (CI verified)
- Added per-job sandbox directory ownership, unique IDs, active-job capacity limits, expiry cleanup and strict marker/path/symlink validation.
- Added a least-privilege executor facade requiring explicit workspace read/write and subprocess capabilities plus one-use approval; network and host-level capabilities are rejected.
- Added focused regression tests for lifecycle, capacity, forged markers, path traversal, symlinks, expiry, capability checks and approval absence.
- Existing managed execution still uses Linux bubblewrap/prlimit only; no Windows/macOS OS-enforced execution or full browser/GUI automation is claimed.
- Verified on commit `7688b821500003e62529879c15f05c63d41edff3`: Ubuntu 503 passed/6 skipped per Python version; Windows 499 passed/10 skipped; macOS 501 passed/8 skipped; PostgreSQL integration 6 passed; Windows installer build and install/uninstall smoke test passed.

## Latest local sales workflow
- Added deterministic lead-record completeness scoring and a sales overview through CLI `/sales` and desktop CRM.
- Score measures completeness of company name, described need, HTTPS source URL, presence of a business-contact field requiring human verification, and indicative estimate. It is not a sales-conversion probability.
- Reports separate open-pipeline estimates and estimated values of won records; neither is actual cash. Only received payments belong in the finance ledger.
- Lost leads are ranked last and marked do-not-contact. The workflow performs no prospect scraping, automated contact, AI inference or network calls.

## Repository rules
- One shared working branch: `work/pc-first-no-model`.
- Do not change or merge `master` without separate approval.
- Keep API models disabled by default; no local inference, Ollama or additional models.
- No paid services, spending, production deployment, publishing or outbound offers without separate approval.

---

Historical project log follows. Older status statements below are historical and are superseded by the authoritative snapshot above.

# Astra AI — Project State

Updated: 2026-12-18 (public inquiry email handoff; Stage 4 still in progress)


## CURRENT PROJECT SNAPSHOT — authoritative status (2026-12-17)

**Current active stage: Stage 4 — customer portal and hosting. Status: NOT COMPLETE.**

- Public marketing site `web/index.html` is a responsive English-language studio site with services, explicitly labelled demo concepts, delivery process, FAQ and a dedicated project brief page. The brief page requires a client name and reply-to email and offers a `mailto:` inquiry addressed to `platonkindrat@gmail.com`, plus a local downloadable copy. The visitor's email app opens with a prepared message; the visitor must review and send it manually. No form data is uploaded to Astra, no server-side lead/order is created, and no email is sent automatically. The existing Render Static Site remains on this branch and may publish branch updates automatically.
- `web/cloud-index.html` uses the matching design and points to the cloud-only `/zamowienie/` and `/panel/` routes; this cloud Web Service is still not deployed.
- Marketing site navigation has been refactored into independent static pages: Home (`web/index.html`), Oferta (`web/oferta.html`), Realizacje (`web/realizacje.html`), Jak pracujemy (`web/proces.html`), Wycena i brief (`web/wycena.html`) and FAQ (`web/faq.html`). Each page shares the same left-aligned top navigation and responsive mobile menu; Home is a focused landing page and the local brief builder exists only on Wycena i brief.
- Matching cloud-page variants (`web/cloud-*.html`) use separate cloud navigation targets and preserve the cloud order/panel route distinctions. `CloudSite` now serves only the five explicit cloud marketing-page filenames through its static allowlist; matching route tests were added. The cloud API remains undeployed.
- Updated marketing-site regression tests to check that each page exists, internal page links resolve, navigation is left-aligned and keyboard accessible, demo concepts remain disclosed, and the brief generator stays local-only. The latest branch head `b8215580fd5d492c8f42c9370db3e9c2ed145861` has not yet completed CI. The earlier workflow attempt on `54e14dec27d28b3eed568856d6dbfddea8689581` had the main test run cancelled and Windows/macOS runs still in progress; it does not verify the subsequent cloud static-route changes.

- Repository: Shvvit/ai-agent
- Shared working branch: work/pc-first-no-model
- Latest executable code commit: a7affd416223d572d79efb10a79d1caa032daf43
- Verified executable-code/CI head: 75a130d35f5653f8d98221537bad17a18951ca86
- master has not been changed or merged.
- Stage 4 code is implemented for a PostgreSQL-backed cloud API, customer/admin accounts and order panel, deterministic intake-review queue, guarded admin bootstrap, DB-aware health check, and manual backup/restore scripts.
- CI passed on the verified head: Ubuntu Python 3.12/3.13 473 passed + 6 skipped each; Windows Python 3.12/3.13 469 passed + 10 skipped each; macOS Python 3.12/3.13 471 passed + 8 skipped each; PostgreSQL integration 6 passed. Windows installer verification/build/launch smoke test/uninstall-data-preservation check passed. Dependency audit found no known vulnerabilities in audited third-party packages.
- Windows installer artifact: GitHub Actions run 50171517985, artifact 17171171384, 20,184,332 bytes, expires 2026-12-31.
- Hosting is NOT deployed: a Neon Free PostgreSQL project has now been provisioned and its default branch is ready, but it is not yet connected to Render. No Render Web Service, environment secrets or production cutover has been created. The existing static site is intentionally left intact.
- Render Free is not an always-on worker platform: the web service may sleep; the cloud worker is not running 24/7. Intake processing is deterministic and does not generate customer deliverables or use AI.
- No customer payments, outbound offers, paid services, API keys, model calls, card details or private credentials have been activated.
- Launch blockers: owner-side Neon and Render provisioning/authorization; setting secrets privately in Render; live health/login/customer/admin/order-flow tests; real backup/restore rehearsal; privacy, retention, legal and business contact details; abuse/rate-limit review; browser E2E; owner physical-PC acceptance. Public registration remains disabled.
- Do not claim Stage 4 complete or proceed to Stage 5 until the live hosting and acceptance gates are satisfied. Do not merge master or incur spending without separate approval.

The historical stage notes below are retained as a project log; where they conflict with this snapshot, this snapshot is authoritative.


## Repository rules
- Repository: `Shvvit/ai-agent`.
- One shared working branch: `work/pc-first-no-model`.
- `master` remains unchanged; do not merge without separate user approval.
- Stage 1 is one indivisible scope. No sub-stages; perform final integrated verification only after the full agreed scope is implemented.
- PC-first/local-first; no local inference and no Ollama.
- API models are disabled by default. No spending, publishing, outreach, production deployment or financial transactions without separate approval.
- Personal API budget target: 30 PLN/month; users may configure their own limit.

## Stage 1 requested scope
Complete remote model connector with spending guard; managed computer access and system isolation; persistent automation; product creation/delivery; customer acquisition; integrated modules; security, failure and performance verification.

## Implemented
- Offline-first CLI, task engine, SQLite task persistence, atomic task claiming and startup crash recovery.
- Agent conversation history is bounded to 40 messages by default, preserving complete user/assistant pairs; individual task input is capped at 256 KiB.
- Cross-platform process manager derives the current account from OS process identity, preserves Windows domain distinctions, lists same-user processes with O(limit) heap, supports direct PID lookup and permits graceful termination only after interactive confirmation, action-bound one-use approval and PID creation-time revalidation both before and after confirmation; known system processes are protected and forced kill is never used.
- Local project metadata and project-scoped text memory.
- Informational append-only finance ledger and one-use action-bound approvals; pending approvals are bounded to 1,024 by default, expired entries are pruned on issuance and action labels are size/type checked.
- Remote OpenAI-compatible HTTPS client with function calling for workspace file tools; disabled unless explicitly enabled.
- Model configuration rejects non-HTTPS endpoints, credentials in URLs, query/fragment URLs, invalid numeric settings and invalid token limits. Requests are bounded to 100 messages, 32 tools, 256 KiB per message and 1 MiB serialized payload before budget reservation; streamed provider responses are capped at 2 MiB.
- Persistent monthly pre-request budget reservations, provider usage reconciliation, conservative charging on unknown outcomes, atomic cross-instance reservations, and strict finite-Decimal validation for reservation/settlement amounts.
- Persistent SQLite scheduler with transactional cross-process leases, startup crash recovery, bounded retry backoff, renewable heartbeats and per-claim fencing tokens. Job names are capped at 120 characters, JSON payloads at 64 KiB, and invalid/non-finite JSON values are rejected before storage. Stale workers cannot overwrite newer claim state. Delivery remains at-least-once; external side-effect handlers must be idempotent.
- Standalone cross-platform `astra-worker` process with graceful signal shutdown.
- Python validation performs bounded syntax parsing only. Actual Python execution requires explicit typed CLI confirmation and a one-use approval, then Linux bubblewrap/prlimit sandbox; unsupported hosts fail closed.
- Linux sandbox now launches a dedicated process session, terminates the entire process group on timeout, waits for cleanup and returns only a bounded output tail with truncation marker.
- Approval registry, agent history/input bounds and managed process safeguards now have dedicated regression tests.
- Workspace path controls, 2 MB bounded UTF-8 file I/O and atomic writes.
- Local CRM lead tracker and proposal-draft generator linked to leads. Inputs are type-checked and size-bounded. No scraping, automatic outreach or sending proposals.
- Product lifecycle with scoped/building/QA/ready/delivered states, static HTML landing-page generation, HTML escaping, CTA validation, workspace artifact checks, QA evidence and explicit delivery approval.
- Local delivery ZIP for QA-approved products, including HTML, customer handover notes and JSON SHA-256/QA manifest; packaging revalidates the artifact fingerprint and static QA, applies size limits and writes atomically. No upload or publication.
- Static HTML release gate checks document structure, title/heading, viewport/charset/language metadata, heading hierarchy, image alt text, unique IDs, URL-bearing attributes, external-link protections, embedded active content, inline handlers and unsafe CSS URL patterns. Manual QA notes alone cannot bypass the gate.
- Linux managed Python execution uses one-use approval, bubblewrap namespaces, network isolation, read-only OS mounts, writable workspace, prlimit CPU/address-space/process/file bounds and timeout. No plain subprocess fallback.
- Hash-chained SQLite audit log with normalized credential redaction, a strict 1,000-value traversal budget, a 64 KiB serialized-detail cap, append-only SQL guards and tamper/truncation verification.
- SQLite online backup utility with integrity checks and atomic restore; restore refuses to replace a target when WAL/SHM/journal sidecar files are present.
- SQLite backup/restore uses escaped file URIs generated from filesystem paths, including reserved URI characters.
- Deterministic offline integration test covers worker → task engine → workspace → CRM/proposal → product lifecycle → audit → backup/restore.

## Recent additions
- Added `core.task_manager.TaskManager` as a validated persistent task lifecycle facade: create/list/get/claim, pause/resume/cancel/retry and interrupted-task recovery. Payloads are JSON-only, finite-number checked and size bounded. It never executes task payloads itself.
- Added typed task state constants, lifecycle tests for invalid transitions and concurrent claims, and `docs/TASKS.md`.
- Current CI run #569 exposed brittle process-manager tests: the hosted Linux runner happened to use PID 2222, the same hard-coded fake target PID. Tests now isolate the fake host PID and explicitly test self-process denial. CI also exposed a test-helper signature mismatch in the new task-manager tests; corrected.
- CI evidence for run #569: Ubuntu Python 3.12 ran 263 tests with 8 failures (7 process-manager tests affected by the PID collision and 1 task-manager test-helper error). This is a failure, not a pass; fixes are committed and await rerun on the next branch head.

## Latest verification
- A customer handover ZIP workflow and regression tests were added in commit pending CI; it is not considered verified until all CI jobs pass.
- GitHub Actions run #547 (run ID `49527527527`) passed all six OS/Python combinations on commit `0179dd39f00edd627543ebfda74ed1c884821754`: Ubuntu, Windows and macOS with Python 3.12 and 3.13.
- All six jobs completed compilation, the full pytest suite and dependency vulnerability audit successfully.
- This verifies the current branch head's CI suite; it does not replace local execution on the user's PC, browser/visual QA, production checks or the remaining Stage 1 scope review.
- No local execution on the user's PC has been performed. CI success is not a claim that the complete product is finished.

## Important limits — Stage 1 is NOT complete
- Local API budget is a pre-request guard based on configured prices, estimated prompt size and USD/PLN rate. It is not a provider-side spending cap. No provider-side cap is configured. No live paid provider call has been made.
- The model connector remains disabled by default; no credentials were added.
- OS sandbox execution is Linux-only and fails closed unless bubblewrap and prlimit are installed. Windows/macOS sandboxed execution is not implemented.
- Full GUI control, browser automation, device control, cross-platform sandboxing and OS-level policy management are not implemented.
- Scheduler worker is a separate polling process. Astra does not automatically register an OS service. Job delivery is at-least-once.
- Product builder currently generates static HTML landing pages, not arbitrary full-stack applications. Static QA is deterministic but is not a substitute for browser-based visual, accessibility, penetration or cross-browser testing.
- CRM stores manually entered leads and generates reviewable proposal drafts. It does not discover prospects, scrape personal data or send communications.
- No production API server, multi-user authentication/authorization or production deployment is enabled.
- Backup restore drills, off-device backup configuration, adversarial security, fault injection, quantitative resource benchmarks and actual user-PC runtime verification remain outstanding.
- The complete Stage 1 scope still requires full managed-computer functionality and real-world integration validation. Do not mark Stage 1 complete or start Stage 2 until these limits are implemented and verified or explicitly resolved by the user.

## Release and installer tooling
- Added `.github/workflows/release.yml`: explicit `v*` tags trigger the full Ubuntu/Windows/macOS × Python 3.12/3.13 verification matrix; only after all six jobs pass does the workflow build wheel/sdist, generate SHA256SUMS and publish a GitHub Release.
- Added `scripts/install.ps1` and `scripts/install.sh` for Python 3.12/3.13. Both retrieve a wheel from a selected release, verify SHA-256 against the release checksum asset, create an isolated virtual environment and install without administrator privileges.
- Added `docs/RELEASING.md`. No Astra version tag has been created and no release has been published. The existing `desktop-latest` release is an older WlasneAI executable and is not an Astra installer.
- Commit `5ddbaa72ac370f86a93531b623d922e4e93592f5` adds this tooling. CI run #551 (`49611291885`) was queued at the time of this update; installer scripts and release workflow have not yet been executed by CI.

## Verification update — 2026-12-15
- Current working branch head before this CI queue fix: `e17e68fbd60a33183fc168720ebb950ea3818f77`.
- Added fail-closed `SecurityPolicy` primitives for workspace path resolution and opt-in HTTPS navigation with exact/subdomain allowlisting. It rejects non-HTTPS URLs, embedded credentials, non-default ports, query/fragment URLs, localhost, non-public IPs and unlisted hosts.
- Added `BrowserPolicy` as a destination validator only. It is NOT browser automation: no real browser driver, page interaction, form filling, or prompt-injection isolation is implemented by this addition.
- Added least-privilege sandbox capability declarations and validated bounded resource-limit configuration. These types describe and validate policy; OS enforcement still depends on the Linux bubblewrap/prlimit executor.
- Added a compatibility `ProcessManager` name delegating to the existing approval-gated `ManagedComputer`; it does not add process capabilities.
- Added `tests/test_stage1_policy.py` for disabled-by-default networking, allowlist boundaries, unsafe URL rejection, least-privilege permissions and resource-limit validation.
- Current head before the queue fix did not yet have a completed GitHub Actions run. Local runtime tests have not been run in this environment; the repository is being changed through GitHub APIs and is not cloned in an executable local workspace.

## Remaining Stage 1 blockers
- BrowserPolicy validates destinations only; a real browser automation layer with isolated page execution, strict redirect/DNS/IP revalidation, action approval and prompt-injection-resistant separation is still required.
- GUI control is not implemented.
- Windows and macOS OS-enforced sandbox execution is not implemented; arbitrary code execution must remain denied there.
- Several legacy architecture files and test modules remain empty. Their existence must not be counted as implemented functionality. Remaining empty modules include parts of `agents/`, `api/`, `core/`, `memory/`, `models/`, `sandbox/`, `security/` and `tools/`; inspect dependencies before deciding whether each should be implemented or removed.
- No stable Astra release exists. Release workflow and installer behavior still require successful CI execution and installation tests on all supported operating systems.
- No real user-PC installation, upgrade, uninstall, restore drill, quantitative resource benchmark or adversarial security test has been completed.

## Additional security and runtime primitives — 2026-12-15
- Added `CommandGuard`, which validates argv arrays against an explicit executable allowlist and rejects shell interpreters and shell metacharacters. It validates commands only; it does not spawn processes.
- Added `SandboxEnvironment`, which constructs a minimal environment rather than inheriting the host environment, omitting API credentials and allowing only bounded `ASTRA_JOB_*` custom variables.
- Added monotonic execution deadlines and bounded tail output capture with truncation metadata.
- Added a deny-by-default `PermissionManager` facade over action-bound, expiring, single-use approvals.
- Added `EnvironmentSecretProvider` for read-only environment secret resolution; `RemoteModelClient` now uses it instead of reading provider keys directly. No secret is persisted.
- Added regression tests in `tests/test_sandbox_primitives.py` and `tests/test_secrets.py`.
- Previous queue configuration had no concurrency group, so rapid commits could accumulate redundant runs. The new `astra-tests-${{ github.ref }}` group permits one active run and only the newest pending run; `cancel-in-progress: false` deliberately protects an active six-job matrix from cancellation. This limits backlog without disabling any OS/Python combination.
- Security boundary note: URL allowlisting alone does not defend against DNS rebinding or redirects to private IPs. Since no real browser transport is implemented, the current BrowserPolicy only validates destinations and must not be treated as an SSRF-safe browser driver.

## Task lifecycle and resource enforcement — 2026-12-15
- Added `core.task_manager.TaskManager`: bounded JSON task creation, list/get, atomic claim, pause/resume/cancel/retry and interrupted-task recovery. Task payloads are never executed by this manager; execution stays in the separately permissioned worker/agent path.
- Added explicit `TaskState` values and `docs/TASKS.md`; tests cover lifecycle transitions, invalid payloads, missing IDs and concurrent claims.
- Integrated `sandbox.ResourceLimits` into Linux `ManagedExecutor`. CPU time, address-space memory, process count, open-file count and per-file size are now passed to `prlimit`; wall time is clamped to the configured ceiling and captured output is capped to the lower of configured output limits.
- Added runtime-command construction tests proving the configured resource values reach `prlimit`, plus validation tests for malformed limits.
- Hardened install failure behavior: Linux/macOS installer removes a partially created virtual environment on failure; Windows installer does the same. Uninstall PowerShell syntax is now checked in CI as well as install PowerShell syntax.
- Release workflow now validates an existing version tag before publication; only stable semantic version tags `vMAJOR.MINOR.PATCH` are accepted. It does not create missing tags automatically.
- CI run #573 (run ID `49615017148`) for commit `c2f17c732f513f8c98e1e769a97108677263c30c`: Ubuntu Python 3.12 and 3.13 passed all 274 tests, Windows Python 3.12 and 3.13 completed successfully, while macOS was still queued at the time. This was not a full matrix pass.
- Added `scripts/ci_package_smoke.py` and a six-platform CI step to build wheel/sdist, install the wheel into a fresh isolated virtual environment, start the installed CLI and worker entry points, and verify uninstall. This verifies package build/install behavior in CI; it does not yet test the interactive shell uninstallers or in-place upgrades.

## CI runner queue investigation — 2026-12-15
- Run #578 completed successfully across all six OS/Python combinations.
- Run #579 on commit 20ef0f90 completed Ubuntu and Windows (4/6 jobs), while both macOS jobs remained queued for more than one hour. This confirms the remaining delay is macOS runner allocation, not a test process hang.
- To prevent macOS runner scarcity from holding the primary CI gate and its concurrency group, the fast workflow now covers Ubuntu/Windows (Python 3.12/3.13), while a separate macOS workflow runs the same compile, pytest, package smoke and pip-audit checks independently on Python 3.12/3.13.
- This separation does not make macOS capacity faster; macOS compatibility remains unverified until the separate macOS workflow completes. Do not treat the fast workflow alone as full cross-platform verification.


## Desktop application and Windows installer — pending verification
- Added `apps.desktop.main`: Tkinter desktop shell for the existing AgentEngine, task list, local CRM/product views and resource health. Task execution is moved to a background thread so the window remains responsive. The application does not enable models; default inference remains offline. A configured remote model is required for successful agent responses.
- Registered the `astra-desktop` package entry point.
- Added `scripts/install-windows.ps1`: per-user install from the extracted source tree, Python 3.12/3.13 and Tkinter preflight, isolated venv, pip installation, Start Menu shortcut and optional desktop shortcut. It refuses to overwrite an existing venv and removes a newly created venv if installation fails.
- Added `scripts/uninstall-windows.ps1`: explicit `REMOVE` confirmation, limited to the current user's Programs directory; removes venv and created shortcuts while preserving other files/data.
- Added `docs/DESKTOP_WINDOWS.md` and README instructions. Python 3.14 is intentionally rejected because project metadata requires Python >=3.12,<3.14.
- CI PowerShell parser now includes both new Windows scripts. This change is not verified until the resulting CI run passes. No executable installer binary has been built or published. User-PC installation and visual acceptance remain outstanding.


## Astra Web storefront prototype — 2026-12-15
- Added a responsive static storefront in `apps/web/` with service cards for websites, web applications and automations.
- Added category-specific configurator questions, four selectable visual styles with live sample preview, a local-only inspiration image preview (PNG/JPEG/WebP, maximum 5 MiB), and indicative price ranges by selected service variant.
- Added basic client-side contact-field validation and responsive/reduced-motion styling.
- Historical Stage 1 snapshot: the original storefront was a demo and did not transmit customer data. Stage 2 replaces that form with a local order API. No backend, customer accounts, admin panel, hosting provider or production deployment has been configured.
- Added `docs/WEB_STOREFRONT.md` and `tests/test_web_storefront.py` describing and checking the prototype boundaries.
- Cloud 24/7 requirement remains an architecture target: production needs a separately hosted API/worker, protected database and file storage. The user's PC must be a desktop client only, not the public server. No hosting/domain purchase or deployment was made.
- Verification is pending CI for the storefront commit. No browser visual/accessibility testing or production security testing has been performed.

- Updated the Tk desktop shell with a dark Astra theme (notebook, buttons, tables, labels and chat/input surfaces) to align its visual identity with the web storefront. This is a styling change only; it does not yet turn the desktop app into a remote cloud client.


## Stage 2 — implementation started
- User explicitly authorized beginning Stage 2 on the existing shared branch `work/pc-first-no-model`. Do not create a stage-specific branch and do not merge to `master`.
- Stage 2 target: turn the static demo into a usable customer workflow; expand the desktop application and product delivery workflow; build lead discovery/research and approval-gated outreach preparation; improve project generation/QA; prepare a cloud-ready API/worker architecture without paid services, deployment, or model inference.
- Integrated order workflow: standard-library WSGI storefront/API, SQLite persistence, bounded JSON validation, same-origin checks, per-route process-local rate limits, health endpoint, service-specific requirements, server-side estimate and private reference-image upload. Payments, public read/admin endpoints and external contact remain disabled.
- Reference images are optionally uploaded to a private local directory outside the static web root, with signature/size checks and SHA-256 metadata. Orders store customer name, email, service, style, complexity, category-specific requirements and optional description; production privacy notice, retention policy, authenticated admin workflow and deployment security review remain required.
- API starts on loopback only by default (`127.0.0.1:8765`). Public hosting/reverse-proxy configuration is not enabled. The in-memory rate limiter is process-local and is not sufficient as the only anti-abuse control for a multi-instance public deployment.
- Stage 1 known blockers remain visible and must not be described as resolved: cross-platform managed execution, GUI/browser automation, production auth/API hardening, full-stack generation, off-device restore drills, adversarial/fault-injection tests, browser visual QA, resource benchmarks and user-PC installation verification.
- Stage 2 work is not complete until its full scope and the integrated test/security/performance checks are finished. This commit is an initial implementation within the active stage, not a stage completion report.

- Stage 2 update: the desktop CRM now includes a local "Zapytania" view backed by the same SQLite order store as the local intake API. The view displays customer name, requested service/detail, style, status and timestamp; it deliberately omits email from the list view. The order store exposes only a bounded recent-list method for local application use; no public API read endpoint was added.


- Stage 2 update: incoming quote requests can now be explicitly converted from the desktop "Zapytania" view into local CRM leads. Conversion requires selecting a request and confirming; the email is only read locally, and a one-time link is recorded in the intake database to prevent repeated conversion. No email or offer is sent.


- Stage 2 update: CRM leads now retain a source label and optional HTTPS source URL. The desktop CRM supports manual lead capture and generates locally saved, review-only outreach drafts for a selected lead. Draft generation requires a user-provided concrete offer; drafts are never sent automatically. This supports a low-cost customer acquisition workflow using public business information, referrals and direct human review.


- Stage 2 update: the static-site generator now supports four fixed visual themes (modern, elegant, bold, friendly), optional service cards, responsive layout, semantic sections and reduced-motion handling. All customer-supplied text is HTML-escaped; generated pages remain offline/static and must pass the existing HTML security/quality inspector before approval.


- Stage 2 update: the customer configurator now asks category-specific questions (website pages/features, app users/workflow, automation tools/trigger) and captures a simple/standard/advanced complexity level. The API validates the service-specific schema and persists the answers with the order; desktop conversion includes these details in the CRM lead.


- Stage 2 update: introduced a shared server-side pricing module. Estimates are based on service variant and complexity, returned to the storefront after submission and stored with each order in minor currency units. They are explicitly non-binding and do not trigger payments.

- Stage 2 update: the desktop app now lets the operator prepare a local proposal draft for a selected CRM lead and generate a static website demo through the product pipeline, including automated HTML QA and a handover ZIP. The UI clearly states that the site is not published and still requires a manual browser review.

- Stage 2 update: local quote requests now have guarded lifecycle transitions (`new → reviewed → proposal → won`, or `lost`). The desktop operator can advance or close a selected request; terminal states cannot be advanced.
- Stage 2 update: the local WSGI server now serves the storefront and order API from the same origin. Static paths are allowlisted, traversal is rejected, and storefront responses include CSP and browser security headers. Google Fonts import was removed so the storefront works without external font requests.


## Stage 2 — scope and acceptance
- Stage 2 is in progress. The implementation is intentionally being delivered as one integrated stage on `work/pc-first-no-model`.
- Current implementation includes: same-origin local storefront/API; service-specific requirements and complexity; server-side non-binding pricing; SQLite request storage and lifecycle; desktop request-to-CRM conversion; source-tracked manual leads; review-only outreach and proposal drafts; four-theme static website generation; automated HTML QA and delivery ZIP; static asset packaging.
- The storefront is served locally by `py -3.12 -m api.server` at `http://127.0.0.1:8765/`. It is not public hosting and is not 24/7.
- Stage 2 is NOT complete. Final full test suite is intentionally reserved until the implementation scope is finished. CI runs triggered by intermediate commits are not accepted as the final stage verification.
- Remaining stage work: finish integrated code review and missing tests, verify package contents and cross-platform CI, browser flow and desktop workflow, fault/security checks, and resource checks. Production cloud hosting, customer/admin authentication, payments, full-stack app generation and outbound communications remain excluded or require a separately approved follow-up. Local reference-image upload is implemented, but public storage is not.
- See `docs/STAGE2_ACCEPTANCE.md` for the acceptance checklist and explicit non-goals.

- Stage 2 update: quote requests can include one optional PNG/JPEG/WebP reference image (maximum 5 MiB). The API checks the declared MIME against file signatures, bounds PNG dimensions, writes a generated filename atomically with restrictive local permissions, stores SHA-256 metadata, and exposes no public file-read route. The desktop details view shows attachment metadata and local path.

- Stage 2 update: corrected the earlier Stage 2 note about reference images; they are now uploaded to private local storage, not merely previewed in the browser. The public read path remains disabled and no antivirus scanning is claimed.

- Stage 2 update: added a deterministic offline CSV report automation recipe, schedulable through the persistent worker. It supports bounded CSV parsing, optional grouping and numeric sums, safe workspace-only paths and atomic Markdown output; it does not require or invoke an AI model.

- Stage 2 update: the persistent worker now supports the deterministic `csv_report` job. The CLI can schedule it with `/schedule-csv-report`; the worker runs it without invoking a model, shell or network connection.

- Stage 2 update: the desktop app now lists persistent automation jobs, allows scheduling a CSV report and toggling a selected job. The UI explicitly instructs the operator to run the separate `astra-worker` process; scheduling alone does not execute jobs.

- Stage 2 update: desktop, local web server, CLI and scheduler worker now use a shared per-user data directory independent of current working directory. Workspace, task/audit/business/scheduler DBs are shared by the entry points; the order DB path is shared through `get_order_db_path()`. Data and workspace directories use restrictive POSIX permissions where supported.

- Stage 2 desktop update: added a local project registry with per-project workspace directories, a dedicated Projects view, a Clients view based on won CRM leads, and renamed the System panel to Settings.

- Stage 2 update: the desktop project registry and Clients view are integrated. The development web server now selects an IPv6-capable WSGI server for `::1`; IPv6 loopback URLs are formatted correctly. Public/wildcard binds remain rejected.

- Stage 2 update: the desktop Settings view now displays the resolved per-user data, workspace and order-database paths. CSV automation returns workspace-relative paths in POSIX form consistently across operating systems.

- Stage 2 update: the desktop Settings panel can explicitly start/stop the same-origin storefront on loopback and open it in a browser. It never binds to public/wildcard interfaces; the UI labels this as a local preview, not public hosting.

- Stage 2 update: CRM can import up to 500 manually reviewed public-business records from a UTF-8 CSV (5 MiB cap), validate fields and HTTPS source URLs, skip duplicates against existing CRM and within the file, and report rejected rows. Import is local-only; it does not fetch websites, scrape contacts or send outreach.


- Stage 2 update: `/backup` now includes an integrity-checked SQLite snapshot of incoming orders and a separately verified ZIP of private reference uploads. The archive rejects symlinks/special files, limits files to 5 MiB each, 500 MiB total and 1,000 entries, checks ZIP CRC/path safety, publishes atomically and applies restrictive POSIX permissions. The CLI's shared order-database path import was also corrected.

- Stage 2 update: the desktop-owned loopback storefront server now selects an IPv6-capable WSGI server for `::1`, matching the standalone development server. Added a conditional IPv6 health-check regression test; IPv6-unavailable runners skip it explicitly.


- Stage 2 update: private order-upload backups now have a guarded restore path. ZIP extraction rejects traversal, absolute/drive/backslash paths, symlink/special entries, duplicate names, encrypted entries and oversized content; it extracts into a staging directory and swaps atomically with rollback to the prior directory if publication fails. Regression tests cover restore success, traversal, size limits and symlink entries.

- Stage 2 update: CRM now stores a persistent lead activity timeline. Lead creation, status/note changes and desktop-created proposal/outreach drafts plus storefront conversion are recorded locally; desktop exposes a per-lead history view. Activity summaries and event types are bounded/validated and events are foreign-key linked to leads.

- Stage 2 update: the desktop CRM now supports an explicit lead status/note editor. Status values are constrained to the five supported pipeline states; updates are written to the persistent activity timeline and the desktop refreshes after saving. Controller tests cover valid and invalid status submissions.

- Stage 2 update: CRM leads now support persistent tasks with optional timezone-aware ISO 8601 deadlines normalized to UTC. Tasks have open/done/cancelled states, create/update activity events and are manageable from the desktop CRM; no external reminders are sent.

- Stage 2 update: CRM lead tasks are persisted per lead, support optional timezone-aware ISO 8601 deadlines normalized to UTC, bounded descriptions and open/done/cancelled states. Desktop and CLI can create/list/update tasks; task changes append activity events. Validation and regression coverage include malformed status types, control characters, naive timestamps and missing leads.

- Stage 2 update: added a resource regression smoke test for 100 valid storefront requests from distinct loopback clients, with persistence verification, a 20-second CI bound and a 64 MiB tracemalloc allocation bound; delivery-package size is checked against 2 MiB. These are broad regression guards, not production capacity claims.


## Stage 2 final CI verification update — 2026-12-16
- Verified the latest branch head `d6ceb71236d17323f6414f82093ebc83cb8edaf0` against both final GitHub Actions workflows.
- Main Astra tests run `49672553894` completed successfully: Ubuntu Python 3.12/3.13 and Windows Python 3.12/3.13 (4/4 jobs).
- macOS compatibility run `49672554090` completed successfully: macOS Python 3.12 and 3.13 (2/2 jobs). The previously queued macOS Python 3.13 job is no longer pending.
- All six supported OS/Python jobs completed compilation, test suite, package build/install smoke test and dependency audit successfully. Platform-specific installer syntax checks also passed where applicable; non-applicable checks were skipped by workflow conditions.
- The CI workflow results verify the automated matrix only. They do not prove interactive desktop usability, browser visual quality or correct installation/runtime on the user's physical PC.
- Stage 2 remains pending final operator acceptance on the user's PC: install using the documented Windows installer, launch Astra Desktop, start the local storefront, submit a test request, confirm it appears in Desktop, convert it to a CRM lead, create a proposal draft, generate and inspect a static-site delivery ZIP, run a CSV report through the worker, and verify backup/restore using disposable test data.
- No production deployment, public hosting, real payments, external outreach or model/API activation has been performed. Do not mark Stage 2 complete until the user-PC acceptance checklist is executed and its result recorded.

## Public website foundation — 2026-12-16
- Added an isolated, dependency-free Polish marketing website in `web/index.html`; it is static-only and does not expose the desktop agent, local storefront API, CRM, filesystem tools, scheduler, model connector, secrets or customer data.
- Added `web/README.md` with local preview and Render Free Static Site configuration: Root Directory `web`, empty Build Command, Publish Directory `.`.
- Added `tests/test_public_site.py` regression checks for Polish document metadata, unique IDs, no forms/scripts, no inline event handlers, no unsafe URL schemes and no external network assets.
- The page currently contains no working contact channel, form, analytics, cookies, payment flow or personal-data collection. Business contact details and legally required disclosures must be configured before real customer enquiries are accepted.
- Deployment has NOT been performed. Use Render **New → Static Site**, not Web Service. Do not deploy the existing Python agent as a public web service. No paid resources were selected or purchased.
- Automated regression test is added to the existing pytest suite but has not yet been executed by CI on this commit. No browser visual test or local PC test has been performed; this work is not marked complete until CI and manual review pass.

## Windows desktop installer — implementation added (2026-12-16)

- Added PyInstaller spec for the Tkinter desktop entry point, including required runtime package resources and excluding test/scientific-computing packages.
- Added Inno Setup definition for a single per-user `AstraAI-Setup.exe`, Start Menu shortcut, optional desktop shortcut, no administrator requirement, and user-data preservation.
- Added a guarded PowerShell build script requiring Python 3.12/3.13 and Inno Setup 6; it emits a SHA-256 checksum.
- Added Windows GitHub Actions workflow: full pytest + compile + PowerShell parser validation first, then build, packaged-executable smoke checks, and 14-day artifact upload. It does not create a tag or GitHub Release.
- Added regression tests for installer configuration and offline-by-default model behavior.
- Implementation commits: see branch history beginning with `0dd524ed5bd993c82b214d5d9c27f85f9684b5f6`; subsequent fixes include `fddd0e2ee82854fe559423fff7fb13db59e838c7` and `b661480c3a1e83df98b1a99e032fec7cff9d4d38`.
- Important: the Windows workflow must complete successfully before an EXE is considered build-verified. No installer binary has yet been downloaded, installed, or tested on the user's PC.


## Windows installer path correction — 2026-12-16
- GitHub Actions confirmed the full test job passed, but the Windows packaging job failed before PyInstaller analysis: `SPECPATH` is the directory containing the spec file, so `parents[2]` resolved one directory above the repository. Corrected the repository-root calculation to `parents[1]` in the spec and its regression test. The installer remains unverified until a subsequent Windows build creates and smoke-tests `AstraAI-Setup.exe`.


## Windows installer — analiza powtarzających się błędów (2026-12-16)

- Run #16 (`49884958871`) nie testował aktualnego zestawu plików: został uruchomiony na commicie `e800f086`, który zmieniał wyłącznie spec PyInstallera. Test regresyjny został poprawiony dopiero w następnym commicie `061f7055`; zatem błąd `parents[2]` w logu dotyczył nieaktualnego snapshotu, a nie aktualnej wersji testu.
- Przyczyna procesowa: aktualizacje plików były wysyłane jako osobne commity. Każdy push uruchamiał workflow, więc CI mogło pobrać pośredni stan repozytorium. Zmiany powiązane z buildem należy teraz publikować jako jeden atomowy commit (Git tree + commit + fast-forward ref update).
- Test ścieżki sprawdza teraz również rzeczywistą semantykę `Path`: katalog `packaging/windows` musi wskazywać root repozytorium przez `parents[1]`, a `parents[2]` musi być innym katalogiem.
- Workflow instalatora anuluje starszy run po nadejściu nowszego commita. Po kompilacji weryfikuje SHA-256, cichą instalację, start zainstalowanej aplikacji, ciche odinstalowanie i zachowanie danych użytkownika.
- Run #16 zakończył się niepowodzeniem na przestarzałym snapshotcie: 399 passed, 1 failed, 4 skipped; build job został pominięty i artefaktów nie utworzono. Nie jest to dowód niepowodzenia aktualnego head `40ab1ec`; aktualny zestaw wymaga nowego pełnego runa.


## Windows installer compiler invocation failure — 2026-12-16
- Run #19 (`49886439629`) passed the full `verify` job, including compileall, pytest and PowerShell parser validation.
- PyInstaller successfully produced `dist/desktop/AstraAI/AstraAI.exe`; the build then failed while invoking Inno Setup: PowerShell reported `The term 'C' is not recognized`. The installer smoke test and artifact upload were skipped; no setup artifact exists for this run.
- Updated the build script to resolve the compiler executable to a scalar path and invoke it with a splatted argument array, avoiding ambiguous parsing of the Windows drive-letter path. Added regression assertions for this invocation and updated installer documentation.
- The next workflow must pass the complete build, checksum, silent install, application startup, uninstall and user-data preservation checks before the installer is considered ready. No EXE is yet available to the user.

## Stage 3 — agent completion (in progress, 2026-12-16)

- Stage 3 is the final agent-build stage before Stage 4 hosting and public customer interfaces. It must deliver a usable, safely bounded agent and desktop workflow; Stage 4 is reserved for public hosting, customer portal and storefront improvements.
- Confirmed current working branch: `work/pc-first-no-model`, head before Stage 3 work: `76bedf4067a986f3d88de2dfffecffe8584af3b2`. `master` remains untouched.
- Verified existing CI for that head: Astra tests run `49887597502` passed Ubuntu/Windows Python 3.12/3.13 (4/4); macOS run `49887597515` passed Python 3.12/3.13 (2/2); Windows installer run `49887597522` passed verify and build jobs. Artifact build success does not replace physical-PC installation acceptance.
- Stage 2 physical-PC acceptance checklist remains unconfirmed. This is recorded as a separate operator acceptance item; no false claim of local installation or browser testing is made.
- First Stage 3 implementation slice: added `business.treasury.TreasuryStore`, an editable default profit split of owner 60%, reserve 15%, growth/server 15%, operations 10%, monthly net-profit preview, one-time immutable allocation snapshots and exact grosz rounding. Allocations use only recorded ledger income minus recorded expenses. No bank transfer or automatic payment is possible.
- Treasury regression tests and `docs/TREASURY.md` added. This is not completion of Stage 3; full agent orchestration, safe execution, autonomous operations, desktop integration and full stage verification remain in scope.

- Extended the treasury module with manual income/expense entry in Desktop and CLI, monthly preview, editable percentage configuration and explicit typed confirmation before saving an allocation snapshot. Financial entries and allocations are audit logged. No bank transfer capability was added.

- Added automatic background scheduler execution inside Astra Desktop while the app is open. It shares the persistent scheduler and cross-process leases, uses the user's resolved workspace for CSV reports, and requests graceful shutdown when the window closes. The standalone `astra-worker` remains supported; no OS service is installed and no work runs while the PC/Desktop is off. Added background-thread and offline CSV-worker tests.

- CI for desktop background-worker addition exposed one failing new CSV-worker test: the fixture encoded literal backslash-n sequences instead of newline characters. Corrected the fixture to join rows with actual LF characters. The failed run is not counted as a pass; the corrected head requires a fresh full CI rerun.

- Added safe agent workspace tools: bounded one-level file listing; read/write denial for common secrets, private keys, credentials, SQLite/database files and sensitive credential directories (safe `.env.example` templates remain allowed); syntax-only Python validation; deterministic static HTML QA. Expanded BaseAgent's registered function tools and added regression tests. No shell, browser networking or arbitrary code execution was enabled.

- The first CI run for expanded agent tools found a test-fixture issue: the static HTML QA correctly rejected a minimal page with no navigation/CTA links. Updated the positive fixture to include a safe same-page CTA; the production QA rule remains unchanged. The failing run is not counted as a pass; rerun required.

- Added automatic HTML deliverable QA to AgentEngine: it validates generated HTML using the static quality gate and can request bounded repairs from the same configured model (maximum 120 KB repair context and configured finite retry count). Added safe path handling and offline integration tests for pass/fail/repair. Python remains syntax-only and is never executed automatically.


## Stage 3 — automated verification snapshot (2026-12-16)

Code head verified: `e0b2cb0a3f7efeadc17a2e8221962be8c132c778` on `work/pc-first-no-model`. All three CI workflows for this exact head completed successfully:

- Astra tests run `49921618080`: Ubuntu Python 3.12 and 3.13 — 430 passed each; Windows Python 3.12 and 3.13 — 426 passed, 4 skipped each.
- macOS compatibility run `49921618064`: Python 3.12 and 3.13 — 428 passed, 2 skipped each.
- Windows installer run `49921618067`: verify and build/smoke-test succeeded. Artifact `17056731874`, `AstraAI-Windows-Setup-e0b2cb0a3f7efeadc17a2e8221962be8c132c778`, 20,180,429 bytes, SHA-256 `096bc7a83d4c19f5c2664d9af58c1bf173941a50907e0698af204a84e25e4e4a`, expires 2026-12-30.
- These results verify CI and the Windows package smoke test, not installation/operation on the user's physical PC. The Stage 2/desktop manual acceptance checklist remains pending.
- The model API remains disabled by default. No API spend, external model, production deployment, customer outreach or payment action was performed.
- Desktop scheduler runs while Astra Desktop is open; it is not an always-on service when the PC is off or the app is closed. Stage 4 hosting is needed for hosted 24/7 operation.
- Stage 3 code changes are implemented and automated verification passed. Final operational acceptance still requires the user's PC test and, when authorized, remote API configuration within the agreed hard budget.


## Stage 4 — cloud hosting implementation snapshot (2026-12-17)
- Stage 4 cloud implementation is in progress on the shared branch `work/pc-first-no-model`; no changes to master.
- Added a separate PostgreSQL-only cloud backend (`api/cloud.py`) with tenant/customer records, password hashing (PBKDF2-HMAC-SHA256), hashed opaque sessions, HttpOnly/Secure cookies, CSRF validation, exact-origin CORS, bounded JSON requests, login/registration throttling, order intake, customer-scoped order lists and admin status updates.
- Added a cloud WSGI application and Render Web Service blueprint. It serves the public marketing page, order configurator, and a customer/admin panel from one origin. The local `api.server` loopback-only restriction remains unchanged.
- Connected the existing storefront submit endpoint to the cloud order route, added session-aware redirect to login, and changed reference-image behavior: images remain a local browser preview and are not uploaded to cloud.
- Added an HTTPS-only desktop cloud API client and a desktop Astra Cloud tab with login, order listing and logout. Passwords are not persisted; the session remains in memory. Remote agent execution is not implemented.
- Added cloud backend unit/security tests, static route tests, Node syntax checking for panel JS, cloud docs and optional cloud dependencies.
- Hosting boundary: Render Free web services sleep after 15 minutes and have ephemeral local filesystems. Render Free Postgres expires after 30 days and has no backups; free background workers are unavailable. The blueprint therefore creates no database and no worker. `DATABASE_URL` must be manually configured to a durable PostgreSQL provider. No paid resources were created.
- No production deployment, database, admin secrets, email provider, payments, model API, or customer data were configured or activated.
- Stage 4 is NOT complete. Remaining acceptance includes full desktop UI cloud integration, durable DB provider and backup/restore plan, cloud upload storage, privacy/retention/legal content, production security tests, live hosting setup, browser tests, end-to-end account/order/admin workflow, and complete cross-platform CI.


## Stage 4 — implementation verification (2026-12-17)
- Latest code commit: `2af3f40f52015122e89d5455b26de6e390f3f7f9` on `work/pc-first-no-model`. Master remains untouched.
- The existing Render Static Site remains compatible: it serves `web/index.html`; the new cloud Web Service uses `web/cloud-index.html` so backend-only routes are not exposed as broken links on the old service.
- Desktop app now includes Astra Cloud login and order-list sync. Credentials are not stored; HTTP session exists in memory only.
- Public account registration is disabled by default and requires explicit privacy consent; the cloud service fails closed without PostgreSQL, HTTPS origin, and administrator secrets. Remote PostgreSQL connections require TLS.
- Final CI on code commit `2af3f40f52015122e89d5455b26de6e390f3f7f9` passed:
  - Ubuntu Python 3.12: 446 passed, 2 skipped.
  - Ubuntu Python 3.13: 446 passed, 2 skipped.
  - Windows Python 3.12: 442 passed, 6 skipped.
  - Windows Python 3.13: 442 passed, 6 skipped.
  - macOS Python 3.12: 444 passed, 4 skipped.
  - macOS Python 3.13: 444 passed, 4 skipped.
  - PostgreSQL integration: 2 passed.
  - Build/package smoke tests and dependency audits passed; Windows installer verify/build/smoke passed.
- CI does not validate live Render deployment, real external DB failover/backups, browser end-to-end flows, or production privacy/legal readiness.
- Stage 4 remains INCOMPLETE: no Render Web Service was deployed, no external database or secrets configured, no production domain cutover approved, and no paid worker or model API enabled. Agent inference/task execution remains on the PC and is not hosted 24/7.


## Stage 4 update — durable cloud intake queue (2026-12-17)
- Added PostgreSQL `cloud_jobs` queue. A new customer order and its intake job are inserted in one database transaction.
- Added exclusive job claims using `FOR UPDATE SKIP LOCKED`, bounded leases, expired-lease recovery, five-attempt retry handling with backoff, worker ownership checks and bounded JSON results.
- Implemented `api.cloud_worker` as a deterministic, allowlisted order-intake review worker. It produces a structured scope brief and advances a successfully reviewed order to `reviewed`; it does not execute customer code, call a model, send messages, publish, or accept payments.
- Added unit tests for worker payload validation, all service categories (including the `current_tools` automation field) and processing contract, plus PostgreSQL integration tests for enqueue/complete and exclusive claims.
- Fixed customer registration frontend to submit the explicit consent checkbox value expected by the API. Public registration remains disabled by default.
- Updated `docs/CLOUD_HOSTING.md` with worker behavior, command and hosting constraints.
- Not yet verified by a completed CI run. The repository is edited through GitHub APIs and is not available as an executable local checkout in this session; no local pytest, PostgreSQL service, browser E2E or resource benchmark has been run.
- Stage 4 remains IN PROGRESS. Product generation/execution in cloud, AI API configuration, customer-facing job-result view, payments, legal/privacy readiness, prospect sourcing, monitoring, off-site backups, production database, deployment and always-on worker hosting remain unresolved. No paid resources or external actions were activated.



## Stage 4 — consolidated free hosting and cloud intake update (2026-12-17)

This section supersedes earlier Stage 4 snapshots above where they conflict.

- Shared branch: `work/pc-first-no-model`. Master was not modified or merged.
- Cloud service remains a separate Render Web Service so the existing Render Static Site is not broken. The cloud service serves `web/cloud-index.html`, the order configurator, customer/admin panel and API on one origin.
- Added strict worker input validation against the exact storefront service/detail/style/complexity enums, exact per-service requirement keys, string-only requirement values (maximum 500 characters), description limit (1,500 characters), bounded JSON size and safe integer estimate bounds.
- Added deterministic on-demand intake processing after order creation and when an authenticated customer/admin opens the order list. The Render Blueprint starts only the web API; it does not start a separate polling worker process. Queue claims use PostgreSQL leases, and the worker processes only `order_intake_review`; it does not call AI, create finished websites/apps, execute customer code, send mail, contact customers or collect payments.
- Expanded the customer/admin panel with a safe, text-only order detail view (description, service settings, requirements, customer email for admins and estimate), session restoration after reload, localized status labels and synchronized admin status updates. Added static regression tests to guard against HTML injection and stale status state.
- No worker runs while the service is idle. On Render Free, the web service may sleep after inactivity and only attempts queued work again after a later user request wakes it. A free Render Background Worker is not available; this is not 24/7 agent hosting.
- Recommended no-card database candidate: Neon Free PostgreSQL, with current published limits of 1 GB storage/project, 100 CU-hours/project/month and 5 GB public network transfer/project/month; compute scales to zero after five minutes idle. Free plan has no automated backup schedule, so a separate backup/restore procedure must be configured and tested before real customer data is accepted.
- Added `docs/LAUNCH_READINESS.md` documenting required real business/controller details, contact, privacy/retention, customer terms, backup/restore and security procedures. Public registration remains disabled by default; do not enable it until the policy and business details are completed.
- The website's contact channel is still not configured. Public sales intake is not ready to be announced until the owner supplies the real contact and legal/business information and the cloud service is deployed.
- No Neon project or Render Web Service has been created; no database URL, administrator secrets, API key, payment method or customer data has been configured. No production deployment or outreach was performed.
- Model API remains disabled. There is no model API key. Zero-cost mode means deterministic intake review only; it does not yet provide autonomous AI product generation. No promise of automatic earnings or always-on operation is made.
- Final CI passed on branch head `51eeaa64f4f56b1917df01ec86728cf6982fff11`:
  - Astra tests run `50168676948`: Ubuntu Python 3.12 and 3.13 — 470 passed, 5 skipped each; Windows Python 3.12 and 3.13 — 466 passed, 9 skipped each.
  - PostgreSQL integration in the same run — 5 passed.
  - macOS compatibility run `50168676851`: Python 3.12 and 3.13 — 468 passed, 7 skipped each.
  - Package build/smoke tests and dependency audits passed on the Ubuntu/Windows/macOS matrices. `pip-audit` reported no known vulnerabilities in audited dependencies; it notes that the local `astra-ai` project package is not published on PyPI and therefore cannot be audited against that index.
  - Windows installer run `50168630827` passed verification, build, launch smoke test and uninstall data-preservation check. Artifact `17167919358`, `AstraAI-Windows-Setup-8e7607ea22a2d680768edb57dad796b234092a2d`, 20,182,011 bytes.
- CI validates source tests, PostgreSQL queue/tenant integration, package build and installer smoke tests. It does not validate live Render deployment, a real external database backup/restore, browser end-to-end behavior, public privacy/legal readiness or continuous 24/7 execution.
- The verified executable-code head is `51eeaa64f4f56b1917df01ec86728cf6982fff11`. Subsequent commits `713da19bbe9e732a1f629d82ac857964c5dc9ad8` and `160f7eb0489e371d31493b0fd61a9a75ae591517` update documentation only; no executable code changed after the verified head.
- Remaining external owner actions after code verification: create a Neon Free project (no card required), create the Render Web Service from `render.yaml`, set its private environment variables without sharing secrets in chat, and provide genuine business/contact/privacy information before public registration is enabled. The assistant cannot access the user's Render account or create these external resources without an authorized connection and required owner details.

## Stage 4 update — operational safeguards and customer-visible intake (2026-12-17)

- Hardened administrator bootstrap: a configured admin email that belongs to a customer now blocks startup; an existing admin must match the configured password rather than silently ignoring a changed secret.
- Added expired-session cleanup during session creation and a PostgreSQL-backed /healthz readiness probe (SELECT 1) so a live web service is not reported healthy when its database is unavailable.
- Changed browser session cookies to SameSite=Lax and rejected credential-bearing configured origins.
- Exposed the deterministic intake_review result from the latest successful queue job in customer/admin order lists; the panel now displays next action, missing information and the strict no-AI/no-customer-code/no-contact execution policy using safe DOM text.
- Added manual PostgreSQL custom-format backup and explicitly confirmed restore scripts. Backups are private by default, verified with pg_restore --list and SHA-256. Restore requires a matching database-name confirmation and a separate destructive-action token.
- Added unit/static regression tests and CI bash syntax checks for the backup/restore scripts. Actual provider backup, off-site storage and restore rehearsal remain pending; these scripts do not create automatic backups or guarantee recovery.
- New code changes are committed on the shared branch only. master remains untouched. CI for the verified code head passed; subsequent commits in this documentation section only update project records.
- External hosting is still blocked on owner-side Render and Neon connection/authorization. The Render and Neon connections have been offered in ChatGPT; no accounts, projects, databases, secrets, paid resources or deployments have been created by these changes.
- Public registration remains disabled pending real legal/business/contact details. No customer data should be collected before launch readiness is completed.


## Final CI verification for operational hardening (2026-12-17)

- GitHub Actions run 50171666114 on 75a130d35f5653f8d98221537bad17a18951ca86: Ubuntu 3.12/3.13 each 473 passed, 6 skipped; Windows 3.12/3.13 each 469 passed, 10 skipped; cloud PostgreSQL integration 6 passed.
- macOS run 50171666331: Python 3.12/3.13 each 471 passed, 8 skipped.
- Windows installer run 50171517985: verification, build, launch smoke test and uninstall/data-preservation check succeeded. Artifact 17171171384, 20,184,332 bytes, expires 2026-12-31.
- Dependency audit reported no known vulnerabilities in audited third-party dependencies; the unpublished local project package is outside the PyPI index audit.
- These results do not constitute live hosting, physical-PC owner acceptance, browser E2E, or a provider backup/restore rehearsal. Stage 4 remains open until those external gates are completed.
- CI links: https://github.com/Shvvit/ai-agent/actions/runs/50171666114 ; https://github.com/Shvvit/ai-agent/actions/runs/50171666331 ; https://github.com/Shvvit/ai-agent/actions/runs/50171517985


## Hosting provisioning update — 2026-12-17 (Neon connection)
- The connected Neon account was verified. Organization "Платон" is on the Free plan.
- Created Neon project astra-production (blue-forest-19342522) in aws-eu-central-1, PostgreSQL 17, default branch main (br-floral-firefly-bg4lqn34); provider reports branch state ready.
- The Neon account rejected changing the compute suspend interval; project was created with provider-default scale-to-zero behavior. Project history retention is set to the Free-plan maximum accepted by the API (21,600 seconds / 6 hours).
- Render workspace and existing static site were inspected. Existing site Astr at https://astr-5fzi.onrender.com remains unchanged and is still a static site on work/pc-first-no-model.
- No Render Postgres instance or cloud Web Service exists yet. The Neon connection string and admin secrets have not been transferred to Render. No deployment was triggered and no customer-facing cutover occurred.
- Next required operation is a separately authorized creation/deployment of the new Render cloud Web Service, followed by setting DATABASE_URL, ASTRA_ADMIN_EMAIL, ASTRA_ADMIN_PASSWORD, and exact ASTRA_ALLOWED_ORIGIN privately in Render. Do not expose secrets in chat or commit them.
- The service must remain Free; note that Render Free sleeps and Neon Free scales to zero. This does not provide guaranteed 24/7 execution. Public registration remains disabled and launch acceptance is still pending.


## 2026-12-18 — Website navigation and accessibility refinement
- Added a keyboard-accessible mobile navigation panel to both public and cloud marketing pages, with Escape-to-close, focusable controls, responsive behavior and a skip-to-content link.
- Fixed the marketing-site accessibility test regex so it actually detects form controls and associated labels instead of matching literal backslash sequences.
- Automated deployment remains tied to the existing Render Static Site branch; no production backend, order submission, contact channel or payments were activated.


## 2026-12-18 — Visual polish pass
- Refined both public and cloud marketing pages with a restrained background grid and softer ambient lighting, clearer visual hierarchy, more consistent rounded surfaces, improved card depth, button states, form focus states and responsive spacing.
- Added subtle hover feedback for service and concept cards; respects reduced-motion preferences.
- No new third-party assets, fonts, trackers or runtime dependencies added. No customer claims, testimonials or completed portfolio items fabricated.
- Public Render Static Site auto-deploys from the shared work branch. Full CI for this visual pass is pending; verify current workflow runs before marking this refinement complete.


## 2026-12-18 — Agency-style website organization refinement
- Benchmarked common digital-agency information architecture: concise navigation, outcome-led services, clearly labelled work/concepts, delivery process, pricing explanation and one clear next action.
- Reorganized public and cloud site navigation labels around Offer, Concepts, How we work, and Pricing & brief.
- Expanded service cards with concrete deliverables so visitors can understand what each service includes.
- Added a transparent pricing explanation covering scope, complexity/integrations and post-launch operating costs; no unsupported fixed prices or guarantees were added.
- Clarified that the project brief is the next step and retained the existing privacy boundary: the public static brief is generated locally and is not submitted to a server.
- Kept the demo portfolio explicitly labelled as concepts, not client case studies. No testimonials, client logos, awards or performance claims were invented.
- Added responsive styling and regression coverage for the new navigation, service details, pricing factors and section links.
- Commits: public page `d0dca654bfa2b0ca0a32518f96775569ecefc4d0`; cloud page `f4c2773a7cb1a96e97166f765f1d0c7a9f0c73c1`. CI and live deployment verification pending.


### Final website organization pass — 2026-12-18
- Completed the pricing/brief section on both public and cloud variants with three explicit cost drivers: project scope, functional complexity/integrations, and post-launch hosting/licensing/maintenance.
- Aligned mobile navigation labels with desktop navigation and changed the public CTA to the action the current static page can actually perform: prepare a local brief.
- Fixed a duplicated-backslash regex in the mobile-navigation ID regression assertion so the test counts actual HTML IDs rather than a literal backslash sequence.
- Latest implementation commits: `0172616bee1323a3224ad0629a1b596139dea6a0` (public navigation), `0242e33a24723da0569a1cba07091b50ac8d57b3` (cloud navigation), `14b6a87961a11c550e7a1f0685e3395038bf7ca8` (regression test).
- Full CI for the final branch head and Render live deployment status remain to be verified. No backend, payment processing, live customer submission, or production API activation was added.


- CI exposed one stale audit expectation: the public page intentionally has two inline scripts (accessible mobile navigation and local brief generation), while `tests/test_public_site.py` still expected one. Updated the assertion to match the actual two documented behaviors. Previous run: 481 passed, 6 skipped, 1 failed solely on this outdated count. Rerun on the new test commit is pending.


### Mobile menu button alignment — 2026-12-18
- Shifted the complete mobile menu button 8px left consistently across all six public pages and their six cloud counterparts. Only visual positioning changed; menu functionality and desktop layout remain unchanged.


### Mobile menu button flush-left alignment — 2026-12-18
- Positioned the complete mobile menu button at the far-left edge of the viewport/header on all public and cloud pages. Desktop navigation and menu behavior remain unchanged.


### Mobile header overlap repair and customer intake status — 2026-12-18
- Reworked mobile header spacing on all six public pages and six cloud counterparts: the hamburger button remains at the left edge of the header while the brand is offset by 54px, preventing the button from covering the logo. Desktop navigation is unchanged.
- Added regression assertions for the reserved logo space on public and cloud pages.
- Current public static site still has a local-only brief download; it does not receive or transmit customer inquiries. A real submission path requires an authorized Astra contact mailbox or a deployed, secured cloud API. Do not claim live intake until end-to-end submission and receipt are tested.
- Cold marketing emails are not sent to public business addresses without the legally required prior consent. Potential leads can be researched and a business card/intro can be prepared for opt-in contacts.
- Gmail connection was suggested for outbound communication but is not yet confirmed. No email was sent.
- Render static site is configured for auto-deploy from this branch; final deployment and live browser behavior must be checked after the final commit. GitHub Actions results are required before marking the repair tested.


### English-only website localization — 2026-12-18
- Translated all twelve standalone website pages (six public pages and six cloud counterparts) into English, including navigation, headings, service descriptions, project brief fields, FAQ copy, buttons, status messages, accessibility labels, page titles, SEO descriptions and document language metadata (`lang="en"`).
- Kept the public and cloud page structures aligned. The project brief remains local-only and does not submit data to the server; this limitation is stated in English.
- Added/updated regression checks for English document language, English navigation/copy, brief privacy wording and English demo disclosures.
- Static source audit of all twelve HTML pages found no remaining Polish diacritics in visible text nodes; language metadata is `en` on every page. This is a source-level audit, not a full browser visual/E2E test.
- Render Static Site auto-deploys from `work/pc-first-no-model`; check the latest deployment and live pages after CI. The cloud order and client portal still require the separate cloud backend deployment and must not be presented as live on the public static site.


### English copy final QA — 2026-12-18
- Completed a second pass over all twelve public/cloud HTML pages to remove mixed-language leftovers in the services, process, home hero, client portal labels, brief status, and form placeholders.
- Fixed a brief-page heading that had become an accidental mixed phrase during bulk localization; it now reads “Project brief”.
- Verified all twelve documents declare `lang="en"`, have English page titles and descriptions, and contain no Polish diacritics in visible text nodes. Also scanned visible text for common remaining Polish UI terms; no matches remained.
- Regression test `test_all_website_copy_is_english_without_mixed_polish_labels` added. CI for the final commit is pending; prior rapid commits caused intermediate runs to be cancelled by the workflow concurrency policy.
- The current brief still downloads locally and does not create a server-side lead. No customer outreach email was sent; the Gmail connection has not been confirmed and unsolicited marketing messages are not sent without the required prior consent.


### English localization — final verification and deployment — 2026-12-18
- Final tested website commit: `8e48135aee35dd4214ac4d26ba191a55898e35bd`.
- GitHub Actions `50186747877` (Astra tests): success. Ubuntu Python 3.12/3.13: 482 passed, 6 skipped each; Windows Python 3.12/3.13: 478 passed, 10 skipped each; PostgreSQL cloud integration passed. Package smoke tests passed and pip-audit reported no known vulnerabilities.
- GitHub Actions `50186747961` (macOS compatibility): success. macOS Python 3.12/3.13: 480 passed, 8 skipped each; package smoke tests passed and pip-audit reported no known vulnerabilities.
- Render static-site deployment `dep-dci7bl1ksfps73frv7vg` completed successfully and is live for commit `8e48135aee35dd4214ac4d26ba191a55898e35bd` at `https://astr-5fzi.onrender.com`.
- Render deployment was triggered manually because the configured auto-deploy had not picked up the newer branch commits. No master merge was performed.
- Source audit verified all 12 public/cloud pages use `lang="en"`, have English titles/descriptions, and contain no Polish diacritics in visible text nodes. A browser-based live visual/E2E check could not be completed because the hosted page was not accessible to the inspection browser; successful Render deploy is confirmed, visual acceptance remains to be checked in a normal browser.
- Lead research produced three prospects, not customers: Czarodzieje Ogrodów, Margo Schody and PestPatrol DDD. No outreach was sent. Polish PKE Article 398 requires prior consent for electronic commercial marketing; a public email address alone is not consent. Gmail connection is also not confirmed.
- Important sales blocker remains: the public brief builder only downloads a local file; it does not submit inquiries to Astra. The cloud order backend is still not deployed. A real inquiry channel requires a configured receiving address or the separately deployed cloud API. Do not tell prospects they can submit live orders until this is implemented and tested.


## 2026-12-18 — Project treasury payment-control foundation (CI verified)

- Added `business/payment_control.py`: normalized provider-verified successful payment events are atomically and idempotently recorded as income; duplicate event/payment IDs cannot double-book receipts.
- Added balance and available-funds calculations, payout reservations, guardian-review state gated by the local `ASTRA_GUARDIAN_APPROVAL_TOKEN`, manual-only payout reconciliation, and recurring cost schedules. The desktop action queues due monthly bills for review; it does not run an automatic scheduler or pay bills.
- Extended the desktop Skarbonka with available ledger balance, payout request queue, payout request creation, recurring hosting/domain cost setup and manual queueing of due costs.
- Added focused tests for payment idempotency, invalid/unverified events, insufficient funds, payout reservation/reconciliation, recurring schedules, underfunded recurring costs, concurrent reservations and desktop actions.
- Full CI passed on commit `bae4d102ba76be7dd664e2069d093173af90a0a9`: Ubuntu Python 3.12/3.13 524 passed + 6 skipped each; Windows Python 3.12/3.13 520 passed + 10 skipped each; macOS Python 3.12/3.13 522 passed + 8 skipped each. Total: 3,132 passed, 48 skipped, 0 failed. PostgreSQL integration: 6 passed. Dependency audits completed successfully. Windows installer build and install/uninstall data-safety smoke test passed. Artifact `17268289301` (20,204,759 bytes; expires 2027-01-01).
- Workflow runs: Astra tests `50393864765`; macOS compatibility `50393864673`; Windows installer `50393864663`.
- The first CI attempt on `2720a2042c15fe80a275b212171d627df2e4e4b5` exposed a recurring-cost test fixture with no seeded ledger funds. The test fixture was corrected in `bae4d102ba76be7dd664e2069d093173af90a0a9`; the complete cross-platform matrix then passed.
- This is not a payment gateway or bank account. There is no checkout link, public webhook route, provider adapter, payout API or automatic transfer. The event-recording method trusts only an upstream provider adapter's verification result; provider-specific signature verification still needs to be implemented and reviewed before any live webhook is accepted.
- The displayed available balance is an accounting-ledger balance, not a confirmed bank/provider balance. Payout approvals and payment reconciliation do not move funds. Recurring costs are queued only after the user presses the desktop action.
- Because the project owner is under 18, a parent/legal guardian must arrange the legally appropriate account and contracting/tax setup. No provider, bank account, credential, paid service, production deployment or real transaction was activated.
- Live payment intake, provider webhook signature verification, provider payout execution, real bank balance synchronization and automatic hosting settlement remain blocked pending the guardian-led account arrangement and explicit production authorization.


## 2026-12-18 — Stripe Checkout technical integration (test-mode only; activation blocked)

- Added `api/stripe_gateway.py`: Stripe-hosted one-time Checkout Session creation, request idempotency, test/live key gating, strict Checkout URL validation, timestamped webhook HMAC verification (five-minute tolerance), and normalization of paid PLN Checkout Session events.
- Extended PostgreSQL cloud schema with payment requests, unique provider event/session/PaymentIntent records and a gross-revenue ledger. Payment requests can be created only by an authenticated administrator for an order already in `proposal` state; final amount is an explicit admin-entered amount in grosz.
- Added cloud API routes for admin checkout creation and public signed Stripe webhook intake. A verified paid event must match the pending payment request, order, exact amount, currency and Checkout Session before it can mark the order `won` and create one ledger entry.
- Added admin-panel controls to create a Checkout link and customer-facing link display. Card details stay on Stripe-hosted Checkout; no card data is handled by Astra.
- Added tests for Checkout request payload/idempotency, invalid amounts, live-mode fail-closed behavior, signature verification/replay window, unpaid/wrong-currency event rejection, webhook route, admin-only checkout route and PostgreSQL payment idempotency/ledger behavior.
- Live payments remain disabled. No Stripe account, keys, webhook secret, bank account or beneficiary has been configured. No payment, payout, hosting charge or real transaction has been performed.
- Render currently hosts the static website only (root directory `web`); the cloud backend is not deployed. The new endpoints are therefore not publicly reachable until a separate backend deployment is approved.
- Manual payouts are expected to be requested from the verified Stripe Dashboard to a legally appropriate project bank account. Astra does not yet initiate payouts or synchronize provider balance, refunds, disputes or fees.
- Automatic hosting settlement cannot be sent directly from the Stripe balance to Render. The proposed flow is Stripe payout to the dedicated project bank account, with the hosting provider charging a payment method attached to that same account. This arrangement requires guardian/account-holder setup and approval.
- CI passed on code commit `f275e6e55c0659300d8ae1ffce76f102934bae2d`: Ubuntu Python 3.12/3.13 539 passed + 8 skipped each; Windows Python 3.12/3.13 535 passed + 12 skipped each; macOS Python 3.12/3.13 537 passed + 10 skipped each. Total: 3,222 passed, 60 skipped, 0 failed. PostgreSQL integration: 8 passed.
- Workflow runs: Astra tests `50397036895`; macOS compatibility `50397036870`; Windows installer `50397036846`. All completed successfully. Dependency audits completed successfully. Windows installer build and install/uninstall data-safety smoke test passed. Artifact `17270739889` (20,201,980 bytes; expires 2027-01-01).
- The first CI attempt exposed a stale timestamp in the webhook test fixture; it was fixed to sign with the current timestamp. The final cross-platform matrix then passed. No unresolved CI failures remain for the tested commit.


## 2026-12-18 — Stripe Checkout integration verification and activation boundary

- Verified code commit: `f275e6e55c0659300d8ae1ffce76f102934bae2d`.
- Final CI results: Ubuntu 3.12/3.13: 539 passed + 8 skipped each; Windows 3.12/3.13: 535 passed + 12 skipped each; macOS 3.12/3.13: 537 passed + 10 skipped each. Aggregate: 3,222 passed, 60 skipped, 0 failed.
- PostgreSQL integration: 8 passed, including payment-request creation, admin-only access, proposal-state gate, duplicate webhook idempotency and single ledger insertion.
- Dependency audits passed. Windows installer build and install/uninstall data-safety smoke test passed. Artifact `17270739889`, 20,201,980 bytes, expires 2027-01-01.
- The Stripe adapter and admin/customer UI are technically ready for **test-mode configuration**. No provider account, keys, webhook secret, bank account or live transaction exists.
- The existing Render service is a static website rooted at `web`; the cloud backend with these payment endpoints is not deployed. No production deployment was performed.
- Stripe's agreement requires a parent/legal guardian to act as representative when an account holder is under the age of majority (and does not permit users under 13). Adult representative and legal/tax arrangement remain external prerequisites.
- Payouts are not automated by Astra. A verified Stripe merchant can request a payout from Stripe to the appropriate project bank account. Automatic hosting billing must then charge a payment method attached to that same project account; Stripe funds are not sent directly to Render by this implementation.
- Current stage status: code and CI complete; real-money activation, account verification, test/live credentials, backend deployment, payout setup and automatic supplier billing remain blocked pending guardian/account-holder arrangements and separate authorization.


## 2026-12-19 — Astra Cloud staging preparation

- Scope: prepare a test-only Render Blueprint for a separate `astra-cloud` backend and PostgreSQL database, preserving the existing static website.
- Target branch: `work/pc-first-no-model`; `master` unchanged.
- Blueprint: Frankfurt region, free web plan, free 1 GB Postgres, manual deploys only, public registration disabled, Stripe Live mode explicitly disabled.
- `ASTRA_ALLOWED_ORIGIN` and `ASTRA_PUBLIC_BASE_URL` use Render's documented `RENDER_EXTERNAL_URL` self-reference. Admin email/password remain manual private environment values; never enter them in chat or source.
- Remote Postgres now defaults to enforced TLS (`sslmode=require`) when the provider's private connection string omits the option; explicit `disable`/weaker SSL modes fail closed. Regression test added.
- Free Render Postgres expires 30 days after creation, has 1 GB capacity and no backups; this is only for short-lived integration tests, not customer data or production.
- No Render resources have yet been created, no deployment has been triggered, and no Stripe secrets have been configured. The next action is Blueprint planning/review, followed by applying only the free staging resources and entering admin credentials privately in Render.


## 2026-12-19 — Public website customer journey (completed and deployed)
- Repository `Shvvit/ai-agent`; shared branch `work/pc-first-no-model`; `master` unchanged. Runtime code commit deployed: `d21d5890dd9d36989dd967ba1ab9570a1648dd1e`.
- Fixed CloudSite routing for the canonical `/cloud-index.html` homepage.
- Public Polish configurator supports visitors without accounts by preparing a reviewable mailto draft. It does not auto-send, upload reference images or store visitor details on the server.
- Authenticated customers retain server-side order creation, deterministic intake review and panel status tracking.
- Removed misleading public signup UI while registration remains disabled. Do not enable signup until an adult responsible operator has approved and published privacy/retention/legal materials.
- CI passed on the deployed code: Ubuntu Python 3.12/3.13: 540 passed, 8 skipped each; Windows Python 3.12/3.13: 536 passed, 12 skipped each; macOS Python 3.12/3.13: 538 passed, 10 skipped each. PostgreSQL integration: 8 passed. Windows installer verification, build and install/uninstall data-safety smoke test passed. Both storefront JavaScript files passed Node syntax checks.
- Dependency audit found no known vulnerabilities in audited third-party packages; local `astra-ai` is not published on PyPI and therefore was not covered by pip-audit.
- Render deploy `dep-dcjdcjq9lscs73ahg2sg` is `live`; Render logs show `/healthz` HTTP 200 and homepage GET HTTP 200. Public URL: https://astra-cloud-1f34.onrender.com.
- Render remains Free / Frankfurt with manual deploys (auto-deploy off). PostgreSQL is Free and expires 2027-01-18; it has no backups and must not hold sensitive/production customer data.
- Public registration remains off, Stripe Live remains off, and no payment or outbound message was activated. Guest inquiries require the visitor to review and send their own email draft; no automatic sending or server-side guest lead storage.
- External browser fetch of Render pages was unavailable in this verification environment; route behavior is covered by passing CloudSite integration tests and Render's health/root request logs.
- See `docs/WEBSITE_CUSTOMER_FLOW.md` for routes, request flow and operating boundaries.


## 2026-12-19 — Mobile menu and configurator return-path fix (in progress)
- User reported that the three-line mobile menu did not work and that there was no clear way back from project creation.
- Added a native HTML disclosure menu to the Polish storefront so mobile navigation does not depend on JavaScript; added a visible return-to-home link in the configurator and after completion.
- Added storefront regression assertions. Full CI and production deployment are pending; production remains unchanged until separately authorized.


## 2026-12-19 — Gmail-only guest inquiry handoff (verification pending)
- Replaced the guest configurator `mailto:` target with Gmail web compose (`mail.google.com`) so iPhone no longer redirects the visitor to its default mail app such as Proton Mail.
- Kept the Astra recipient fixed at `platonkindrat@gmail.com`; the customer's entered email remains included in the brief as the reply-to contact.
- Gmail compose is opened as a reviewable draft; no automatic sending or data upload was introduced. Gmail sign-in/availability is required in the browser or Gmail app.
- Added regression assertions for the Gmail compose URL and absence of `mailto:`. Automated CI, iPhone browser acceptance and deployment are pending.


## 2026-12-19 — Gmail-only inquiry handoff deployed
- CI on commit `01925d05e22f374e57c3f11417fa6f0206f56be6`: Astra tests, macOS compatibility and Windows installer workflows all completed successfully.
- Render service `astra-cloud-1f34` deployed that exact commit; deploy `dep-dcjfdk59el5s739et0rg` reached `live`.
- Render build succeeded; service startup returned HTTP 200 on `/` and health endpoint `/healthz` returned HTTP 200.
- Production deploy is live at `https://astra-cloud-1f34.onrender.com`. Manual iPhone acceptance test is still needed to confirm Gmail opens as expected on the tester's device.
- Auto-deploy remains disabled; no changes to `master`. No emails were sent by this change.


## 2026-12-19 — Anonymous server-side lead intake (implementation pending verification)
- Guest configurator submits directly to `/api/cloud/public-leads`; customer devices do not launch Gmail or another mail app.
- Added PostgreSQL `cloud_public_leads`, schema-validated intake, exact Origin enforcement, existing per-IP rate limiter and admin-only read endpoint `/api/cloud/leads`.
- Admin panel lead inbox added; customer sessions cannot read the lead inbox. No email or push notification is configured; admin must check the panel.
- Automated CI, PostgreSQL integration, security and failure-path tests are pending. Deployment is held pending test evidence and adult approval of customer privacy/retention arrangements. No changes to master.


## 2026-12-19 — Anonymous lead intake verification result
- Implementation commit under test: `441a8376128b7c62a0fd02808fb59e4494a3000d`.
- GitHub Actions Astra tests: Ubuntu Python 3.12 544 passed / 9 skipped; Ubuntu Python 3.13 544 passed / 9 skipped; Windows Python 3.12 540 passed / 13 skipped; Windows Python 3.13 540 passed / 13 skipped.
- PostgreSQL 16 integration: 9 passed, including anonymous lead persistence and admin-only visibility.
- macOS Python 3.12 rerun: 542 passed / 11 skipped. The first run had one unrelated timing-sensitive scheduler lease test failure; rerun passed. macOS Python 3.13 passed.
- Windows installer verification/build passed; Python compilation and storefront JavaScript syntax validation passed; dependency audit passed.
- Not deployed. Real customer lead collection remains gated on adult approval of privacy notice, retention/deletion policy and operational backup/restore. No SMTP/email/push notification is configured; leads appear in the authenticated admin panel only.
- Latest code commit remains on `work/pc-first-no-model`; `master` unchanged.
