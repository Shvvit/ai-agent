# Agent tools

The agent receives only explicitly registered function tools. Current tools:

- `list_files(path, limit)`: single-level workspace listing, bounded to 200 returned entries and 1,000 scanned entries; omits symlinks, credentials, private keys, local databases and sensitive credential directories.
- `read_file(path)`: bounded UTF-8 reads within the workspace; secret and database paths are denied.
- `write_file(path, content)`: bounded atomic UTF-8 writes within the workspace; secret and database paths are denied.
- `validate_python_syntax(path)`: parses Python syntax without executing the file.
- `validate_static_html(path)`: runs deterministic structural, accessibility and active-content checks on static HTML.

No shell, arbitrary process execution, browser network access or automatic code execution is exposed to model tool calling. Actual Python execution remains a separate, explicit approval-gated Linux sandbox operation.

The engine also runs the static-HTML quality gate after an HTML deliverable is created. If the gate fails, it asks the same configured model to repair the file, with a bounded 120 KB repair context and a finite retry limit. Oversized files are not sent back for automatic repair.
