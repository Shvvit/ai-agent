# Changelog

## Unreleased

- Added project-scoped SQLite memory and project metadata.
- Added append-only finance ledger using integer minor currency units.
- Added short-lived, one-use action-bound approvals.
- Added deny-by-default managed Python execution with workspace confinement, timeout and bounded output.
- Wired interrupted task recovery into AgentEngine startup.
- Added tests for project memory, finance validation, approvals and managed execution.
- Documented architecture and security limitations.
- Expanded CI coverage to Windows and Linux with Python 3.12 and 3.13.
- Kept remote model use disabled; no credentials, paid API calls or financial actions were activated.
- Set the pytest-asyncio fixture loop scope explicitly to eliminate the deprecation warning.
