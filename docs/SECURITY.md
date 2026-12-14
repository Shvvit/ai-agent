# Security model

- Offline by default: model API calls are disabled unless separately configured.
- Never commit API keys, access tokens, passwords or private user data.
- Workspace paths reject absolute paths, traversal, null bytes and symlink traversal.
- Managed Python execution is disabled unless a valid one-use approval token is supplied; execution has a timeout, bounded output, isolated Python mode and a minimal environment.
- This executor is not a hardened sandbox. Do not execute untrusted code; use an OS/container sandbox before enabling untrusted workloads.
- Approval tokens are process-local, short-lived and single-use.
- SQLite uses parameterized SQL and bounded lock waits.
- Financial records are informational only; no payment or transfer operations exist.
