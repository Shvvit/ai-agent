# Automation

## Persistent scheduler

Jobs are stored in SQLite and reference registered handler names; serialized job data cannot provide executable code. Active leases are renewed by a heartbeat thread and carry a unique fencing token. A worker whose lease has been replaced cannot overwrite the newer worker's completion state. The CLI can inspect and create agent-task jobs with `/jobs` and `/schedule`.

The scheduler uses transactional cross-process leases. A worker crash leaves a lease that expires, after which another worker can retry the job. Failed handlers use bounded exponential retry backoff. Successful jobs are rescheduled using their configured interval. This is **at-least-once** delivery: if a process crashes after performing an external side effect but before recording completion, the task can run again. Handlers that perform side effects must be idempotent.

## Desktop background worker

Astra Desktop starts the scheduler worker automatically while the desktop application is open. It uses the same SQLite scheduler and cross-process leases as the standalone worker. On closing Desktop, it requests a graceful stop; a running task is allowed up to 10 seconds to finish. If the operator confirms closing while a task is still running, its lease expires and the scheduler can recover the task after restart. The worker does not install an OS service and does not run while the PC or Desktop is off.

## Run as a separate worker

Install Astra in a virtual environment, then start the standalone worker:

```bash
astra-worker
```

Optional tuning:

```bash
astra-worker --poll-seconds 2 --batch-size 10
```

The worker is cross-platform Python code, handles SIGINT/SIGTERM where supported, and shares the same SQLite database as the CLI. Keep the worker process running. For automatic startup, register it with the operating system's service manager (for example, systemd on Linux or Task Scheduler on Windows); Astra does not silently install or register a persistent service.

The worker only knows explicitly registered handlers. The current built-in handler is `agent_task`; adding other automation types requires a reviewed handler implementation. Model requests remain disabled unless separately configured.


## Bounded retries and dead-letter handling
Scheduled jobs have a configurable `max_attempts` (1–20, default 8). After the final failed attempt the scheduler disables the job, clears its lease, and records a dead-letter timestamp and a credential-safe reason. Dead-lettered jobs are excluded from automatic claims. Operators can inspect them with CLI `/dead-letters` and explicitly requeue one with `/job-retry <id>`; a retry resets attempts and schedules the job immediately. `set_enabled(True)` cannot bypass this explicit retry path.


## Operator lifecycle controls

The local CLI exposes a bounded operator lifecycle for existing jobs:

- `/jobs` lists the current schedule.
- `/job-show <id>` displays scheduling, retry, lease and error metadata. The serialized payload is intentionally omitted because it may contain user-provided task data.
- `/job-pause <id>` prevents future claims. It does not interrupt an already running handler or release its lease.
- `/job-resume <id>` re-enables a paused job. A dead-lettered job must use the explicit `/job-retry <id>` path.
- `/job-reschedule <id> <minutes>` validates a 1-minute to 1-year interval and resets the next due time from now. It refuses active leases and dead letters.
- `/job-cancel <id>` permanently removes only a paused, unleased job. Pause it first; an active handler is never forcibly terminated.

Identifiers are canonical UUIDs. The SQLite write is conditional and transactional, so a concurrent worker lease prevents rescheduling or cancellation. These controls are local administrative operations only: they do not send messages, publish products, invoke purchases or transfer funds.
