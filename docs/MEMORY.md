# Astra AI — pamięć lokalna

## Model działania

Astra udostępnia dwa jawne zakresy pamięci:

- **Pamięć sesji** (`ShortTermMemory`) działa wyłącznie w RAM procesu. Ma limit liczby sesji, liczby wiadomości na sesję i rozmiaru wiadomości. Jest usuwana przy zamknięciu procesu i może być wyczyszczona jawnie.
- **Pamięć projektu** (`LongTermMemory`) zapisuje jawnie przekazane wpisy w istniejącej lokalnej bazie SQLite `WorkspaceStore`. Każdy wpis należy do istniejącego projektu; wyszukiwanie i usuwanie wymagają identyfikatora projektu.

`MemoryManager` jest fasadą łączącą te zakresy. Nie zapisuje rozmów automatycznie, nie wysyła treści do sieci ani dostawcy modeli i nie wykonuje inference.

## Wyszukiwanie

`MemoryIndex` używa deterministycznego dopasowania tekstowego i rankingu tokenów. Nie ma bazy wektorowej ani embeddings. `EmbeddingsProvider` kończy się błędem `EmbeddingsDisabledError`, ponieważ embeddingi i lokalne inference pozostają wyłączone.

## Limity i walidacja

- Wiadomości sesji: domyślnie maks. 16 KiB UTF-8, 40 wiadomości na sesję i 100 sesji w procesie.
- Wpis projektu: domyślnie maks. 32 KiB UTF-8.
- Metadane: poprawny JSON, maks. 8 KiB; NaN/Infinity i obiekty nie-JSON są odrzucane.
- Zapytanie: maks. 256 znaków; wyniki: maks. 100.
- Dane wejściowe są parametryzowane w SQLite; projekt nie jest tworzony automatycznie podczas zapisu pamięci.

## Przykład użycia

```python
from memory import MemoryManager

memory = MemoryManager()
project = memory.create_project("Demo", "/path/to/existing/project")
entry = memory.remember_project(project.id, "Klient wymaga formularza kontaktowego", kind="requirement")
results = memory.search_project(project.id, "formularz kontaktowy")
memory.forget_project(project.id, entry.id)

memory.add_session_message("session-1", "user", "Zaprojektuj stronę")
memory.add_session_message("session-1", "assistant", "Zacznę od zakresu")
context = memory.get_session_messages("session-1")
```

Wpisy projektowe są trwałe i wymagają jawnego usunięcia. Polityka TTL/retencji i automatyczne sprzątanie wpisów nie są jeszcze wdrożone. Przed przechowywaniem prawdziwych danych klientów należy zweryfikować podstawę prawną, retencję i kontrolę dostępu. Nie zapisuj sekretów, haseł, kluczy API ani danych płatniczych.
