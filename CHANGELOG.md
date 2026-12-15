# Changelog

## Unreleased — integrated Stage 1 development

- Added a deterministic static HTML quality gate; product readiness now requires structural, responsive metadata and active-content/link safety checks in addition to recorded QA notes.

- Added remote OpenAI-compatible model client with opt-in activation, function calling and local budget reservations.
- Made budget reservation atomic across multiple processes and reconciled provider usage.
- Added persistent SQLite scheduler with cross-process leases, expired-lease crash recovery and bounded exponential retry backoff.
- Added standalone cross-platform `astra-worker` process with graceful shutdown; scheduled jobs no longer depend on the interactive CLI loop.
- Removed unsafe host-process execution from Python validation: generated scripts are syntax-parsed only. Actual execution now requires a typed CLI confirmation, one-use approval and Linux sandbox; unsupported hosts fail closed.
- Added regression tests proving syntax validation does not execute generated code.
- Added CRM-linked proposal drafts with scope, deliverables, price, currency and expiry; drafts remain local and require manual review and sending.
- Added proposal validation and workspace-confinement tests.
- Added a deterministic offline end-to-end integration test spanning worker, task engine, workspace, CRM/proposals, product delivery, audit and backup/restore.
- Hardened audit redaction for common key-name variants and bounded nested payload sizes.
- Fixed the audit tamper test to bypass SQL guards deliberately, so it tests hash-chain detection rather than expecting an ordinary UPDATE to succeed.
- Scheduler no longer releases an active lease when a job is disabled; persistent handler errors omit raw exception messages to avoid leaking secrets.
- Workspace file reads/writes are bounded to 2 MB by default; writes use atomic replacement.
- CRM and product inputs now have explicit type/size bounds. CTA URL validation rejects malformed HTTPS URLs, embedded credentials and control characters.
- Added local CRM lead tracking and product lifecycle.
- Added static landing-page artifact generation with HTML escaping and safe CTA validation.
- Added explicit approval before marking a product delivered.
- Added fail-closed Linux bubblewrap/prlimit execution; unsupported hosts have no insecure fallback.
- Integrated model selection, budget, scheduler, leads and products into the CLI.
- Added hash-chained local audit events, common credential-field redaction and task lifecycle audit entries.
- Added SQLite online backup, integrity validation, atomic restore utility, and `/audit` and `/backup` CLI commands.
- Added tests for audit tampering/redaction and backup/restore integrity.
- Added tests for budget concurrency/restart, tool calling, scheduler concurrency/failure, product workflow and sandbox policy.
- Latest pre-audit CI run #219 passed on Linux/Windows and Python 3.12/3.13; new commits are awaiting CI verification.
- No API credentials, paid requests, external outreach, financial transactions or production deployments were activated.


- Hardened scheduler leases with periodic renewal and per-claim fencing tokens to prevent stale workers from overwriting newer job state.
- Expanded static HTML release QA to check accessibility metadata, heading structure, image alt text, duplicate IDs, URL-bearing attributes, external-link protections, and unsafe inline CSS patterns.

- Hardened remote model configuration and request validation: strict HTTPS endpoint validation, bounded message/tool counts and payload sizes, and conservative usage reconciliation on malformed/unknown provider outcomes.
- Expanded CI to Ubuntu, Windows and macOS with Python 3.12/3.13, dependency vulnerability auditing, bytecode compilation, pip caching and cancellation of superseded runs.

- Product artifacts are now written atomically, and a SHA-256 identity captured at QA is revalidated immediately before delivery to block post-QA modifications.

- Final code-side verification run #421 passed on Ubuntu, Windows and macOS with Python 3.12/3.13: 119 passed on Ubuntu and 118 passed + 1 Linux-only sandbox skip on Windows/macOS; all six dependency audits reported no known vulnerabilities.
- Product lifecycle CLI now supports explicit state transitions, CRM lead updates, exact delivery confirmation, atomic artifact writes and SHA-256 artifact integrity verification.
- Static HTML QA now checks balanced HTML structure, singleton landmarks and strict UTF-8/viewport metadata in addition to URL, CSS, active-content and accessibility checks.
