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
- PersistentScheduler: polling scheduler called by the CLI loop.
- BusinessPipeline: local CRM and product lifecycle; static landing-page generation is currently supported.
- AuditLog: append-only SQLite events linked by SHA-256 hashes, with common secret-field redaction and a chain verifier.
- SQLite backup utility: online consistent snapshots, integrity validation and atomic restore.

## Computer execution
- Workspace file operations are confined by path validation.
- Arbitrary Python execution is denied unless one-use approval is consumed.
- Linux execution uses bubblewrap namespaces/network isolation and prlimit resource limits.
- Unsupported hosts and missing sandbox dependencies fail closed; this is not cross-platform full desktop automation.

## Operational safety
- Backups are explicit CLI operations (`/backup`); restore is a maintenance operation and requires stopping Astra first.
- Audit integrity can be checked with `/audit`.
- Audit hash chains are tamper-evident, not tamper-proof against an administrator with full database access.
