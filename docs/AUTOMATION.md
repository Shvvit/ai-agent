# Automation

Scheduled jobs are stored in SQLite and polled by the CLI loop. The process must remain running for jobs to execute. The scheduler has bounded batches, minimum 60-second intervals and records handler errors. It does not execute arbitrary serialized code: jobs reference registered handler names. Current CLI handler: `agent_task`.

This is not a service/daemon and does not guarantee execution while the computer or CLI is off.
