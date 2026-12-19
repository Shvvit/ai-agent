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
