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
- Cross-platform process manager derives the current account from OS process identity, preserves Windows domain distinctions, lists same-user processes with O(limit) top-N memory, supports direct PID lookup and permits graceful termination only after interactive confirmation, action-bound one-use approval and PID creation-time revalidation both before and after confirmation; known system processes are protected and forced kill is never used.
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
- Static HTML release gate checks document structure, title/heading, viewport/charset/language metadata, heading hierarchy, image alt text, unique IDs, URL-bearing attributes, external-link protections, embedded active content, inline handlers and unsafe CSS URL patterns. Manual QA notes alone cannot bypass the gate.
- Linux managed Python execution uses one-use approval, bubblewrap namespaces, network isolation, read-only OS mounts, writable workspace, prlimit CPU/address-space/process/file bounds and timeout. No plain subprocess fallback.
- Hash-chained SQLite audit log with normalized credential redaction, a strict 1,000-value traversal budget, a 64 KiB serialized-detail cap, append-only SQL guards and tamper/truncation verification.
- SQLite online backup utility with integrity checks and atomic restore; restore refuses to replace a target when WAL/SHM/journal sidecar files are present.
- Deterministic offline integration test covers worker → task engine → workspace → CRM/proposal → product lifecycle → audit → backup/restore.

## Latest verification
- GitHub Actions run #501 tested the current documentation-updated head `20bfd7c98a21e05a8253ca499c59a44925c95a30` across Ubuntu, macOS and Windows with Python 3.12 and 3.13 (six jobs); all six jobs passed compilation, full tests and dependency audit.
- Code-verification run #500 passed all six platform/version combinations. Ubuntu Python 3.12/3.13: 212 passed each; macOS Python 3.12/3.13: 211 passed, 1 skipped each; Windows Python 3.12/3.13: 210 passed, 2 skipped each (platform-specific sandbox/process tests).
- All six dependency audits in run #500 reported no known vulnerabilities; run #501 also completed successfully across all six jobs.
- The CI run caught and exposed six process-manager test failures (stale username lookup and invalid psutil timeout test construction); both causes were corrected before the successful six-job run.
- The latest verified head is `20bfd7c98a21e05a8253ca499c59a44925c95a30`; it includes the state/documentation refresh on top of scheduler payload/type bounds, strict budget amount validation, bounded audit serialization and process-manager fixes. No local execution on the user's PC has been performed.
- Full Stage 1 acceptance is still blocked by the remaining scope and limitations below; CI success is not a claim that the complete product is finished.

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
