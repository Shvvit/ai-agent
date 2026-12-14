# Astra AI

Astra AI is being developed as a **PC-first, offline-capable foundation**. Local tools, project files, workspace management and diagnostics run on the user's computer. AI inference is intentionally disabled until a remote API model is explicitly configured and its budget is approved.

## Current development branch

`work/pc-first-no-model`

## Current operating rules

- No local model inference and no Ollama dependency.
- No API requests in the current no-model phase.
- No API key is required to install or inspect the offline foundation.
- The future model connector will use a remote API (initially planned: OpenRouter), with explicit model ID, cost limits and a hard budget stop.
- Local file and command tools must remain permission-controlled and confined to the configured workspace.
- No publishing, customer outreach, purchases, subscriptions or financial transactions without explicit user approval.

## Development

Requires Python 3.12 or 3.13.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest
python -m apps.cli.main
```

The current CLI supports `/help`, `/status`, `/health`, `/tasks`, `/clear` and `/exit`. Tasks requiring an AI model are intentionally unavailable until the remote connector is implemented and configured.

See [PROJECT_STATE.md](PROJECT_STATE.md) for verified progress and the next work items.
