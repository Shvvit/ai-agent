# Astra AI — pamięć lokalna

## Model działania

Astra udostępnia dwa jawne zakresy pamięci:

- **Pamięć sesji** (`ShortTermMemory`) działa wyłącznie w RAM procesu. Ma limit liczby sesji, liczby wiadomości na sesję i rozmiaru wiadomości. Jest usuwana przy zamknięciu procesu i może być wyczyszczona jawnie.
- **Pamięć projektu** (`LongTermMemory`) zapisuje jawnie przekazane wpisy w istniejącej lokalnej bazie SQLite `WorkspaceStore`. Każdy wpis należy do istniejącego projektu; wyszukiwanie i usuwanie wymagają identyfikatora projektu.

`MemoryManager` jest fasadą łączącą te zakresy. Nie zapisuje rozmów automatycznie, nie wysyła treści do sieci ani dostawcy modeli i nie wykonuje inference. Opcjonalna `MemoryRetentionPolicy` pozwala centralnie ustawić domyślny TTL oraz nadpisania dla konkretnych rodzajów wpisów. Polityka jest jawnie przekazywana do `MemoryManager`; bez niej zachowanie pozostaje bez zmian.

## Wyszukiwanie

`MemoryIndex` używa deterministycznego dopasowania tekstowego i rankingu tokenów. Nie ma bazy wektorowej ani embeddings. `EmbeddingsProvider` kończy się błędem `EmbeddingsDisabledError`, ponieważ embeddingi i lokalne inference pozostają wyłączone.

## Limity i walidacja

- Wiadomości sesji: domyślnie maks. 16 KiB UTF-8, 40 wiadomości na sesję i 100 sesji w procesie.
- Wpis projektu: domyślnie maks. 32 KiB UTF-8.
- Metadane: poprawny JSON, maks. 8 KiB; NaN/Infinity i obiekty nie-JSON są odrzucane.
- Zapytanie: maks. 256 znaków; wyniki: maks. 100.
- Opcjonalny TTL wpisu projektu: 1 sekunda–10 lat; domyślnie brak TTL. `MemoryRetentionPolicy` może ustawić domyślny TTL i wartości per `kind`; pominięcie argumentu `ttl_seconds` używa polityki, jawne `ttl_seconds=None` wymusza brak TTL, a liczba całkowita jawnie nadpisuje politykę. Wyszukiwanie usuwa wygasłe wpisy danego projektu; `MemoryManager.purge_expired_memory()` uruchamia jawne sprzątanie wpisów wygasłych.
- Dane wejściowe są parametryzowane w SQLite; projekt nie jest tworzony automatycznie podczas zapisu pamięci.

## Konfigurowalna retencja

Polityka jest opt-in, ponieważ Astra nie powinna samodzielnie zgadywać okresu przechowywania danych klienta:

```python
from memory import MemoryManager, MemoryRetentionPolicy

policy = MemoryRetentionPolicy(
    default_ttl_seconds=30 * 24 * 60 * 60,
    ttl_by_kind={
        "temporary": 60 * 60,
        "requirement": 180 * 24 * 60 * 60,
        "legal_hold": None,
    },
)
memory = MemoryManager(retention_policy=policy)
```

Wartość per rodzaj wpisu ma pierwszeństwo przed wartością domyślną; `None` oznacza brak TTL. Gdy `ttl_seconds` zostanie pominięty, używana jest polityka; jawne `ttl_seconds=None` wyłącza TTL dla pojedynczego wpisu, a jawna liczba zastępuje politykę. Sprzątanie fizyczne można uruchomić przez `memory.purge_expired_memory()`; metoda zwraca liczbę usuniętych wpisów. Samo skonfigurowanie polityki nie uruchamia okresowego workera ani nie zmienia danych istniejących wcześniej. Harmonogram sprzątania i zatwierdzenie okresów retencji pozostają decyzją operatora.
## Przykład użycia

```python
from memory import MemoryManager

memory = MemoryManager()
project = memory.create_project("Demo", "/path/to/existing/project")
entry = memory.remember_project(project.id, "Klient wymaga formularza kontaktowego", kind="requirement", ttl_seconds=30 * 24 * 60 * 60)
results = memory.search_project(project.id, "formularz kontaktowy")
memory.forget_project(project.id, entry.id)

memory.add_session_message("session-1", "user", "Zaprojektuj stronę")
memory.add_session_message("session-1", "assistant", "Zacznę od zakresu")
context = memory.get_session_messages("session-1")
```

Wpisy bez TTL są trwałe i wymagają jawnego usunięcia. Retencja jest opt-in; Astra nie zgaduje okresu retencji. Wyszukiwanie usuwa wygasłe wpisy danego projektu, a `purge_expired_memory` umożliwia jawne sprzątanie. Nie jest to kompletna polityka zgodności prawnej dla danych klientów. Przed przechowywaniem prawdziwych danych klientów należy zweryfikować podstawę prawną, retencję i kontrolę dostępu. Nie zapisuj sekretów, haseł, kluczy API ani danych płatniczych.


## Bezpieczeństwo wyszukiwania
Zapytania są ograniczone do 256 znaków, a bezpośredni limit SQL do 200 rekordów. Znaki specjalne operatora SQLite LIKE (`%`, `_` i znak ucieczki) są traktowane dosłownie, aby zapytanie użytkownika nie zmieniało się w szeroki wzorzec dopasowania.
