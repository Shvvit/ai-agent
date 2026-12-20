# Astra AI — rejestr narzędzi

`ToolRegistry` jest pojedynczym źródłem definicji narzędzi, które `BaseAgent` udostępnia modelowi. `ToolExecutor` sprawdza nazwę, stan, schemat wymaganych i dodatkowych argumentów, a następnie przekazuje wykonanie do istniejących komponentów.

## Narzędzia wystawione agentowi

| Narzędzie | Cel | Klasa ryzyka |
|---|---|---|
| `list_files` | ograniczone listowanie workspace | read_only |
| `read_file` | odczyt tekstu z workspace | read_only |
| `write_file` | zapis w obrębie workspace przez FileManager | workspace_write |
| `validate_python_syntax` | kontrola składni bez wykonywania kodu | read_only |
| `validate_static_html` | deterministyczna kontrola statycznego HTML | validation |

## Granice

- `run_python` nie jest w definicjach modelu i jest odrzucane przez `ToolExecutor`, nawet jeśli model zgadnie nazwę.
- Nieznane narzędzia, dodatkowe argumenty, brak wymaganych argumentów, błędne typy i wartości poza zakresem są odrzucane.
- Schematy zwracane modelowi są kopiami; mutacja kopii nie zmienia rejestru.
- `write_file` nadal działa tylko wewnątrz workspace i podlega `FileManager` path guards.
- Pole `risk` jest obecnie metadanymi klasyfikacyjnymi, a nie pełnym systemem approval. Narzędzia nie mają dostępu do dowolnej sieci ani produkcyjnego deployu.


## Authorization
- `ToolPermissionPolicy` enforces registry risk classes.
- The interactive desktop agent can request one-operation approval for `write_file`; the operator sees the workspace-relative target, byte count and SHA-256 digest. File content is not included in the prompt or audit record.
- Scheduled/background agents have no interactive approval callback and therefore cannot use workspace-write tools.
- Desktop policies require an attached Security audit sink; missing audit storage blocks operations.
- AgentEngine supplies a deny-by-default policy when a model-callable executor has none. CLI and background workers cannot write without an explicit approval callback; desktop's interactive callback is preserved.
- Successful approvals are audited as `tool.execution.approved` before the filesystem side effect; failure to persist this record blocks the write.
