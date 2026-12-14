# Security model and limitations

- Offline by default. The model API requires explicit `AI_ENABLED=true`, a key, model ID, token prices and exchange rate.
- API credentials are read from environment variables and are never intentionally written to SQLite.
- HTTPS only; redirects are disabled.
- The budget reserves estimated worst-case prompt/output cost before request. It is only as reliable as configured provider prices, token bounds and FX rate. Configure provider-side spending limits separately; Astra does not control provider billing settings.
- Unknown request outcomes are charged at the full reservation. Provider usage above reservation is recorded as reported, even if it exceeds the local budget; subsequent requests are blocked.
- Filesystem access is restricted to the workspace; paths reject traversal, absolute paths and symlink traversal.
- Python execution requires an action-bound one-use approval.
- Linux sandbox: bubblewrap namespaces, isolated network, read-only system mounts, tmpfs home/tmp, writable workspace, prlimit resource bounds and timeout.
- On Windows/macOS or without bubblewrap/prlimit, execution fails closed. No insecure fallback is allowed.
- Sandbox code must still be treated as untrusted; OS/kernel vulnerabilities are outside Astra's guarantees.
- Local audit events are hash-chained and redact common credential fields. The chain detects edits/deletions when verified, but a local administrator who can rewrite the whole database can recompute it; export copies to independent storage for stronger evidence.
- SQLite backups use the online backup API, integrity checks and atomic replacement. Restore must be performed only after all Astra processes have stopped.
- CRM does not send communications or scrape personal information. Delivery/publishing is not automatic and requires explicit approval.
- Financial ledger is informational only; it cannot move money.
