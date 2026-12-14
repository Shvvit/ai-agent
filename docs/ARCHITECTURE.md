# Astra AI architecture — Stage 1

## Runtime boundaries

- The CLI and core runtime run locally on the user's PC.
- The default model adapter is intentionally unconfigured and makes no network requests.
- A remote model adapter may only be activated explicitly, with a model ID, API key and a hard budget policy.
- SQLite stores task state, project metadata, project-scoped notes and a bookkeeping ledger.
- File access is restricted to the configured workspace. Managed Python execution is deny-by-default and requires a one-use approval.
- The finance ledger records user-entered income/expenses only; it does not connect to banks or execute transactions.

## Resource policy

- Standard-library SQLite; WAL mode and bounded busy waits.
- No local inference, model weights, vector database, background daemon or automatic network polling.
- Project memory uses indexed SQLite text matching, avoiding embedding inference and GPU/RAM overhead.
- Worker recovery is performed at runtime initialization.

## Current limitations

- Managed execution is not an OS-level container. It reduces capabilities and requires approval, but is not a security boundary against hostile Python code.
- No GUI automation, browser automation, API server, multi-user authentication or production deployment is included in this foundation.
- The model connector and enforceable provider billing reconciliation require additional implementation and tests before paid use.
