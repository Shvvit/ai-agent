# Astra AI architecture

## Runtime
- Local Python CLI and SQLite persistence.
- AgentEngine records task lifecycle and recovers interrupted work at startup.
- BaseAgent selects the offline model by default. RemoteModelClient is selected only when `AI_ENABLED=true`.
- No local inference, model weights, Ollama or vector database.

## Model and budget path
- HTTPS OpenAI-compatible chat-completions client; redirects disabled.
- A SQLite monthly ledger reserves the maximum estimated cost before sending.
- Prices per million input/output tokens and USD/PLN rate must be configured explicitly.
- Provider usage is reconciled after successful responses; uncertain outcomes consume the full reservation.
- Provider-reported overages are recorded truthfully and block future requests. The local ledger cannot cap a provider invoice when external prices or usage differ from configured estimates.

## Local modules
- TaskStore: task state, atomic claiming and crash recovery.
- WorkspaceStore: project metadata and explicit project-scoped text memory.
- FinanceStore: informational ledger only.
- PersistentScheduler: SQLite jobs, cross-process leases, expired-lease recovery and bounded retry backoff.
- SchedulerWorker: standalone cross-platform `astra-worker` process; uses registered handler names only.
- BusinessPipeline: local CRM and product lifecycle; static landing-page generation is currently supported. Artifacts are atomically written, gated by deterministic HTML structure/safety checks, fingerprinted with SHA-256 at QA and revalidated before delivery.
- AuditLog: append-only SQLite events linked by SHA-256 hashes, with common secret-field redaction and a chain verifier.
- SQLite backup utility: online consistent snapshots, integrity validation and atomic restore.

## Computer execution
- Workspace file operations are confined by path validation.
- ManagedComputer provides bounded process listing and same-user graceful process termination on Windows/Linux/macOS; it never exposes shell execution, command lines or environment variables. Termination requires exact interactive confirmation and a one-use action-bound approval, validates PID creation time to mitigate PID reuse, protects known system processes and never escalates to forced kill.
- Agent-generated Python is syntax-checked only; it is never run automatically.
- The CLI's `/run-python <file.py>` command requires the user to type `RUN`, consumes a one-use action-bound approval, and then invokes the managed executor.
- Linux execution uses bubblewrap namespaces/network isolation and prlimit resource limits.
- Unsupported hosts and missing sandbox dependencies fail closed; this is not cross-platform full desktop automation.

## Operational safety
- Backups are explicit CLI operations (`/backup`); restore is a maintenance operation and requires stopping Astra and the worker first.
- Audit integrity can be checked with `/audit`.
- Audit hash chains are tamper-evident, not tamper-proof against an administrator with full database access.
- Scheduled job delivery is at-least-once. Handler side effects must be idempotent.

## Treasury
- FinanceStore records manually entered income and expenses in an append-only local ledger.
- TreasuryStore previews net monthly profit and snapshots an editable allocation (default 60/15/15/10). Allocation is explicit, one-time per month and rounded in integer grosz. Desktop and CLI expose the planner; all actions are local accounting records only and never transfer funds.

## Deliverable verification
- Python deliverables are syntax-parsed without execution. HTML deliverables are checked with the deterministic static quality gate for document landmarks, metadata, headings, CTA/navigation links and unsafe active content. The engine can request bounded repairs from the same configured model, with finite attempts and a 120 KB prompt cap.


## Managed sandbox lifecycle
- `SandboxManager` creates unique per-job directories under a dedicated local root, applies owner-only POSIX directory/marker permissions, enforces an active-job ceiling and records a small ownership marker.
- Cleanup validates the job identifier, direct-child location, non-symlink directory and ownership marker before deleting. Expiry cleanup leaves unknown, malformed or symlinked entries untouched.
- `SandboxExecutor` is a least-privilege facade over the existing Linux bubblewrap/prlimit executor. Execution requires explicit workspace read/write and subprocess capabilities plus the existing action-bound one-use approval.
- Network and host-filesystem/process-control capabilities are rejected. There is no shell or unsandboxed fallback; unsupported platforms and missing OS sandbox dependencies continue to fail closed.
- The manager/executor are reusable library components. They do not automatically run agent-generated code or enable browser/GUI automation.


## Product module catalog
- `core.module_catalog` is the canonical, immutable inventory of the 14 Astra product areas. It records readiness, capabilities, gaps and dependencies without activating modules or changing runtime configuration.
- The CLI `/modules` command renders this inventory. `ready_local` means a tested local foundation, not production readiness; `partial`, `disabled` and `planned` remain explicit.
- The catalog is descriptive rather than an authorization system. Runtime permissions continue to be enforced by the existing security and execution components.

## Local memory
- `MemoryManager` exposes explicit session memory (bounded process-local RAM) and project memory (existing local SQLite `WorkspaceStore`). No conversation is persisted automatically.
- Project-memory search is deterministic text matching/ranking; there is no vector database, embedding provider, network call or local inference. Embedding requests fail closed.
- Input sizes, metadata JSON, session count and message count are bounded. Project records can be explicitly deleted or assigned an opt-in TTL (1 second–10 years). Expired records are removed during project-scoped search; explicit global/project cleanup is also available. Existing records migrate with no expiry and no default TTL is imposed.

## Agent and tool registries
- `AgentManager` stores explicit agent records and only dispatches records in `ready` state. Default BaseAgent/Planner entries are disabled while the model is unconfigured; specialist roles are registered as planned and cannot run.
- `ToolRegistry` is the single source for the five model-callable tool schemas. `BaseAgent` reads definitions from it and `ToolExecutor` rejects unknown/disabled tools and unknown/missing arguments, invalid types and out-of-range values.
- `run_python` is not model-callable and is rejected even if a model guesses its name. Python validation remains syntax-only. Tool risk labels are descriptive metadata; workspace path guards remain enforced by `FileManager`.


## Local read-only control plane
The local WSGI server wraps the existing storefront and exposes versioned, read-only `GET/HEAD` endpoints: `/api/v1/status`, `/api/v1/modules`, `/api/v1/health`, and (when a real runtime is injected) `/api/v1/runtime`. It binds only to loopback. Non-control-plane routes are delegated to the existing application. Resource failures return a generic 503 without leaking filesystem or OS details. This is a local development/control API, not an authenticated public cloud API.


## Eventing and error contracts
- `core.event_bus.EventBus` provides bounded synchronous in-process pub/sub. Optional `journal_path` enables a bounded SQLite event history with full-sync commits, restart recovery, event-name filtering and owner-only permissions for newly created POSIX files. Persistence occurs before subscriber dispatch; a write failure stops delivery. This is an audit/history journal, not a durable queue: it does not retry handlers or guarantee at-least-once delivery; use the scheduler/worker for long-running work. The journal is opt-in and does not create a database by default.
- `core.error_handler.ErrorHandler` maps exceptions to stable, sanitized public codes. Raw exception messages are not returned to the model or persisted by the task engine.
- `AgentEngine` validates task bounds and repair attempts; it does not retry arbitrary task execution automatically.


## Kontekst wykonania
`core.context.ExecutionContext` przenosi correlation ID, opcjonalny task ID, aktora i ograniczone metadane w zakresie jednego kontekstu wykonania. Kontekst używa `contextvars`, jest przywracany po wyjściu ze scope i automatycznie dostarcza correlation ID do zdarzeń, jeśli publikujący go nie podał. Sekrety i pola przypominające dane uwierzytelniające są odrzucane.

## Desktop local control-plane wiring
- The desktop-owned `LocalStorefrontServer` wraps `AstraWebApp` with `LocalControlPlaneApp`, keeping the control-plane routes available in the desktop runtime as well as the other local server entrypoint.
- The wrapper handles only `/api/v1/status`, `/api/v1/modules`, `/api/v1/health` and `/api/v1/runtime`; all other paths are delegated to the existing storefront application. Runtime diagnostics return 503 when no runtime is injected rather than fabricating state.
- The 16 KiB content-length limit applies only to those versioned control-plane routes. It must not be applied globally to legacy storefront endpoints.
- The desktop server remains loopback-only. This integration does not expose a public cloud API or add mutation endpoints.



## Project-memory expiry
- `WorkspaceStore` adds nullable `expires_at` through a backwards-compatible SQLite schema migration; existing records remain non-expiring.
- `MemoryManager.remember_project(..., ttl_seconds=N)` accepts 1 second–10 years; `None` preserves indefinite retention.
- Project search physically deletes expired records in that project before returning matches. `WorkspaceStore.purge_expired_memory` supports explicit cleanup.
- TTL is opt-in and is not a substitute for a legally reviewed customer-data retention policy.


## Module runtime lifecycle
- `core.module_runtime.ModuleRuntime` is an explicit, synchronous in-process lifecycle coordinator layered over the descriptive `ModuleCatalog`.
- Adapters must be passed by the application composition root as `ModuleAdapter(start, stop)`; there is no dynamic import, plugin discovery, implicit worker launch, network connection or persistence.
- Starting a module recursively starts enabled dependencies first. A failed start marks that module failed and rolls back only dependencies started by that call.
- A running dependency cannot be stopped while a direct dependent remains running. A stop failure preserves the module as running because the outcome is uncertain; it never reports a false stopped state.
- Failed modules require explicit operator-directed `reset_failed` before retry. `snapshot()` and `health()` expose bounded lifecycle state and stable error codes, never raw exception text.
- The runtime is process-local and non-persistent. It is not yet a universal kill switch for legacy entrypoints and must not be interpreted as production orchestration.

- Startup failure triggers a best-effort adapter stop to clean up partially acquired resources. Cleanup failure is exposed only as the stable `start_cleanup_failed` code; the module remains failed until explicit recovery.


## Desktop composition root and managed lifecycle
- `apps.desktop.runtime.DesktopRuntimeController` is the desktop composition root for the implemented Core, Security and Automation runtime adapters. It is the only owner of the desktop scheduler worker thread.
- Core startup opens the bounded SQLite event journal as a table in the existing local `astra.db`; the journal is closed during orderly shutdown. This keeps event history inside the existing consistent SQLite backup/restore boundary. The worker publishes bounded lifecycle/batch/failure events, with only exception type metadata (never exception text) in failure events.
- Security startup verifies the existing hash-chained audit log before Automation may start, then records lifecycle entries. A failed integrity gate prevents the worker from starting.
- Automation starts the existing `SchedulerWorker` on a managed daemon thread. Shutdown joins it with a bounded timeout. If the worker does not stop, runtime remains `running`, dependent Core/Security services are not stopped, and the desktop refuses normal shutdown rather than claiming success.
- `/api/v1/runtime` is a read-only, secret-free health snapshot of the injected process-local runtime. It does not expose lifecycle mutation endpoints. Other local server entrypoints without a runtime injection return a generic 503 for this route.
- This integration covers the desktop Core/Security/Automation composition only. It is not a universal supervisor for all modules or standalone CLI/cloud processes; AI Gateway and payment capabilities remain disabled.


## Task lifecycle observability
- `AgentEngine` can publish safe task lifecycle metadata (`task.started`, `task.completed`, `task.verification_failed`, `task.failed`) to an explicitly injected EventBus. Task prompts, answers, customer content and raw exception messages are never event payloads.
- Event publication failures are logged locally and do not change task execution outcome.

- The EventBus journal's single SQLite connection supports cross-thread publishers only because all connection access and close operations are serialized by the EventBus lock.


## Desktop runtime diagnostics
- The desktop Diagnostics tab reads the same process-local `DesktopRuntimeController.health()` snapshot exposed by the loopback read-only `/api/v1/runtime` endpoint.
- It displays module lifecycle state, enabled flags and stable error codes, plus the latest 20 event timestamps/names. Event payloads, task prompts, customer records and raw exception messages are not rendered.
- The operator can explicitly start or stop the local Core/Security/Automation runtime from the desktop UI. The control-plane HTTP API remains read-only.
- Normal desktop shutdown stops the local storefront HTTP server before stopping runtime dependencies. If either stop operation cannot be confirmed, the window stays open for recovery rather than destroying the UI while a managed service may remain alive.


## AgentEngine security audit wiring
- `AgentEngine.audit_tool_access` defaults to true and injects its task AuditLog into the agent's ToolExecutor when no explicit audit log is already configured. This covers CLI and standalone scheduler-worker composition roots.
- Desktop engines set the option to false; `DesktopRuntimeController` performs injection only after verifying the audit chain and recording the Security startup event. This preserves the desktop startup integrity gate.


## Tool audit risk metadata
- Registry risk labels distinguish `read_only` workspace access, `workspace_write` mutations and `validation` checks (Python syntax parsing and static HTML QA).
- Labels are descriptive audit metadata only; they do not grant capabilities or replace workspace path guards. The verified Security audit is appended before model-callable tool execution and fails closed if persistence is unavailable.


- `ModuleRuntime.stop_all()` performs reverse-topological shutdown, attempts independent modules after failures, and never stops a dependency while a dependent remains running. Desktop shutdown delegates to this common lifecycle path; failures are surfaced through stable codes and the health snapshot.


## Analytics history storage

KPI snapshots are opt-in and local-only. The history store persists only a fixed set of aggregate fields, validates financial/count consistency, uses SQLite transactions, and enforces bounded retention. It intentionally excludes customer names, contacts, lead notes and project descriptions. The CLI exposes capture and bounded history listing; no external telemetry is enabled.


The Analytics history store can return bounded monthly trend points. It selects the latest snapshot per month and computes deltas for aggregate sales, project/product counts, ledger balance and treasury result; it never reconstructs customer-level records.


## Product Factory package verification

The delivery verifier treats ZIP files as untrusted input. It never extracts archive entries, accepts only the three exact handover filenames, rejects duplicate or unexpected paths and bounded-size violations, checks CRC and validates the manifest against the current QA-approved HTML digest. CLI verification is local and audit-logged; no network or publication action is performed.

## Product Factory — granica wieloplikowych paczek

Aktualny kontrakt dostarczania jest jednoplikowy: `index.html`, dokument przekazania i manifest. Rozszerzenie musi pozostać lokalne i deterministyczne. Manifest nowego formatu powinien wyliczać każdy dozwolony plik ścieżką względną, rozmiarem i SHA-256. Weryfikator odrzuca ścieżki absolutne, komponenty `..`, alternatywne separatory, duplikaty po normalizacji, symlinki, katalogi, pliki specjalne, szyfrowanie, nadmierną kompresję/rozmiar i nieznane rozszerzenia.

ZIP nie może być rozpakowywany do workspace podczas weryfikacji. Wpisy należy czytać strumieniowo w ramach limitów i porównywać zestaw z manifestem. HTML/CSS muszą blokować zasoby sieciowe, zewnętrzne fonty/skrypty i formularze bez backendu. Format jednoplikowy schema v1 pozostaje obsługiwany; nowy format wymaga jawnego wersjonowania.


### Stan weryfikacji przed wieloplikowym formatem Product Factory — 2026-12-20
Bazowy commit `1d7008002e1ad334a33931c4e4c15726a0e28177` ma zielone CI na Ubuntu, Windows, macOS oraz cloud integration (runy 50683334618 i 50683334628). To potwierdza istniejący fundament, nie obsługę wieloplikowych aplikacji. Implementacja schematu v2 musi zachować odczyt dotychczasowych paczek v1 i przejść osobne testy bezpieczeństwa przed zmianą statusu modułu.
