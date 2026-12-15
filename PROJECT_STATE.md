# Astra AI — Project State

Updated: 2026-12-15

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
- Cross-platform process manager derives the current account from OS process identity, preserves Windows domain distinctions, lists same-user processes, supports direct PID lookup and permits graceful termination only after interactive confirmation, action-bound one-use approval and PID creation-time revalidation both before and after confirmation; known system processes are protected and forced kill is never used.
- Local project metadata and project-scoped text memory.
- Informational append-only finance ledger and one-use action-bound approvals; pending approvals are bounded to 1,024 by default, expired entries are pruned on issuance and action labels are size/type checked.
- Remote OpenAI-compatible HTTPS client with function calling for workspace file tools; disabled unless explicitly enabled.
- Model configuration rejects non-HTTPS endpoints, credentials in URLs, query/fragment URLs, invalid numeric settings and invalid token limits. Requests are bounded to 100 messages, 32 tools, 256 KiB per message and 1 MiB serialized payload before budget reservation.
- Persistent monthly pre-request budget reservations, provider usage reconciliation, conservative charging on unknown outcomes, and atomic cross-instance reservations.
- Persistent SQLite scheduler with transactional cross-process leases, startup crash recovery, bounded retry backoff, renewable heartbeats and per-claim fencing tokens. Stale workers cannot overwrite newer claim state. Delivery remains at-least-once; external side-effect handlers must be idempotent.
- Standalone cross-platform `astra-worker` process with graceful signal shutdown.
- Python validation performs bounded syntax parsing only. Actual Python execution requires explicit typed CLI confirmation and a one-use approval, then Linux bubblewrap/prlimit sandbox; unsupported hosts fail closed.
- Linux sandbox now launches a dedicated process session, terminates the entire process group on timeout, waits for cleanup and returns only a bounded output tail with truncation marker.
- Approval registry, agent history/input bounds and managed process safeguards now have dedicated regression tests.
- Workspace path controls, 2 MB bounded UTF-8 file I/O and atomic writes.
- Local CRM lead tracker and proposal-draft generator linked to leads. Inputs are type-checked and size-bounded. No scraping, automatic outreach or sending proposals.
- Product lifecycle with scoped/building/QA/ready/delivered states, static HTML landing-page generation, HTML escaping, CTA validation, workspace artifact checks, QA evidence and explicit delivery approval.
- Static HTML release gate checks document structure, title/heading, viewport/charset/language metadata, heading hierarchy, image alt text, unique IDs, URL-bearing attributes, external-link protections, embedded active content, inline handlers and unsafe CSS URL patterns. Manual QA notes alone cannot bypass the gate.
- Linux managed Python execution uses one-use approval, bubblewrap namespaces, network isolation, read-only OS mounts, writable workspace, prlimit CPU/address-space/process/file bounds and timeout. No plain subprocess fallback.
- Hash-chained SQLite audit log with normalized credential redaction, bounded event payloads, append-only SQL guards and tamper/truncation verification.
- SQLite online backup utility with integrity checks and atomic restore.
- Deterministic offline integration test covers worker → task engine → workspace → CRM/proposal → product lifecycle → audit → backup/restore.

## Latest verification
- The latest approval-manager, agent-history, sandbox process cleanup/output bounds and managed process-control changes, including post-confirmation PID identity revalidation, were committed after the previously green CI run. They still require a new CI run and local PC validation; no pass claim is made for these commits.
- Previous GitHub Actions run #425 completed successfully at commit `a5f0949d60d58b3440afc2896936432ad5d5d284`.
- Ubuntu Python 3.12/3.13: 119 passed each.
- Windows and macOS Python 3.12/3.13: 118 passed + 1 Linux-only sandbox skip each.
- All six jobs succeeded. Bytecode compilation succeeded and dependency audit reported no known vulnerabilities in all six environments.
- New sandbox process-group and bounded-output tests have been added after run #425; CI for the latest branch head is required before treating those changes as verified.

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
