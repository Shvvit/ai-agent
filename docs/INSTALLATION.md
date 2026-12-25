# Installation and first run

## Requirements
- Python 3.12 or 3.13.
- Windows 10/11, Linux or macOS for the local CLI and scheduler worker. Managed arbitrary Python execution is currently Linux-only.
- Git and a terminal.

## Install
```bash
git clone https://github.com/Shvvit/ai-agent.git
cd ai-agent
git switch work/pc-first-no-model
python -m venv .venv
```

Activate the environment:

Windows PowerShell:
```powershell
.\.venv\Scripts\Activate.ps1
```

Linux/macOS:
```bash
source .venv/bin/activate
```

Install and run tests:
```bash
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m pytest -q
```

Start the interactive CLI:
```bash
astra
```
If the console script is unavailable, use `python -m apps.cli.main`.

Start the independent automation worker in a second terminal:
```bash
astra-worker
```
The worker polls the shared SQLite job database and continues while its process is running. It exits cleanly on Ctrl+C. For automatic startup after reboot, configure your OS service manager manually; Astra does not register services or require administrator privileges.

## Safe defaults
- The model API is disabled unless `AI_ENABLED=true` is explicitly configured.
- Do not set API credentials or enable models until a provider-side spending cap is configured and token prices/exchange rate are checked.
- The local budget ledger is a pre-request estimate, not a guaranteed provider invoice cap.
- Keep the SQLite database and workspace on a disk with appropriate OS account permissions.
- Linux managed Python execution requires `bubblewrap` and `prlimit`; on other hosts it intentionally fails closed.
- Do not run Astra as an administrator/root account for normal use.

## Local operations
- `/status` — runtime/model status.
- `/health` — basic CPU/RAM/disk metrics.
- `/processes` — list up to 50 processes owned by the current OS account, without command-line or environment details.
- `/process-stop <pid>` — directly looks up the requested PID (not only the visible top-50/top-200 list) and requests graceful termination after exact `STOP` confirmation; only same-user processes are eligible, and force-kill is never used.
- `/budget` — local monthly model reservation ledger.
- `/audit` — verify the local audit hash chain.
- `/backup` — create integrity-checked SQLite backups under `backups/`, including the orders database and a verified ZIP of private reference uploads (when present). The upload archive is capped at 1,000 files, 5 MiB per file and 500 MiB total; restore its contents manually only after stopping Astra.
- `/jobs`, `/leads`, `/products`, `/proposals` — inspect local workflow data.
- `/schedule <minutes> <task>` — create a recurring agent task.
- `/lead-add <company> | <need>` and `/lead-update <id> | <status> | <notes>` — maintain the local CRM; no outbound contact is sent.
- `/product-new <title> | <description>`, `/product-build <id> | <headline> | <body>` and `/product-advance <id> | <QA notes>` — manage the product lifecycle. Delivery requires a separate exact `DELIVER` confirmation.
- `/proposal-new <lead_id> | <title> | <scope> | <deliverables> | <price_minor_units> | <currency>` — create a local proposal draft only.
- `/run-python <file.py>` — Linux-only sandbox execution after explicit confirmation; Windows/macOS fail closed.

## Restore
Stop every Astra and worker process first. Use the Python utility from the project root:

```python
from storage.backup import restore_backup
restore_backup("backups/astra-backup.db", "data/astra.db")
```

Restore atomically replaces the target database after validating the backup. Keep an additional copy of the current database before restoring. Do not restore while SQLite is open in another process.

For private reference uploads, use the guarded ZIP restore helper while all Astra processes are stopped:

```python
from storage.backup import restore_directory_backup
restore_directory_backup(
    "backups/order-uploads-YYYYMMDDTHHMMSSZ.zip",
    "PATH_TO_ASTRA_DATA/order_uploads",
)
```

The helper validates archive paths and file types, rejects symlinks, duplicate paths and encrypted entries, enforces file/count/total-size limits, extracts to a private staging directory and swaps it into place only after validation. It preserves the previous directory if the swap fails. Replace the example archive name and destination with the actual paths shown by Astra.

## Known limitations
This is a development build. It does not provide production hosting, full desktop/browser automation, Windows/macOS process sandboxing, automated prospect discovery/outreach, arbitrary full-stack product generation or provider-side spending enforcement. See [SECURITY.md](SECURITY.md) and [PROJECT_STATE.md](../PROJECT_STATE.md).

## Product handover package
After automated QA moves a product to `ready`, run `/product-package <id>`. Astra creates a local ZIP containing `index.html`, `HANDOVER.md` and `manifest.json`. The command refuses products without QA approval and detects artifact changes since QA. Inspect the package and perform browser/device acceptance before publishing or sending it to a customer.