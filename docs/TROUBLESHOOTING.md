# Rozwiązywanie problemów

## Agent offline nie wykonuje zadania
To oczekiwane przy `AI_ENABLED=false`: nie ma modelu do naturalnojęzykowego planowania. Lokalny CRM, task store, scheduler i statyczna fabryka produktów pozostają niezależnymi funkcjami.

## Lokalny API nie startuje
- Uruchom `python -m api.server`.
- Host musi wskazywać `localhost` lub loopback; nie wystawiaj lokalnego API do Internetu.
- Sprawdź `ASTRA_API_PORT` (1–65535) i czy port nie jest zajęty.

## Testy
```bash
python -m compileall -q agents api apps automation business config core memory models sandbox security storage tools
python -m pytest -q
```
Używaj Python 3.12 lub 3.13. Sandbox wykonania Python wymaga Linux, bubblewrap i prlimit; na innych hostach jest fail-closed.

## Backup i restore
Przed restore zatrzymaj wszystkie procesy Astra. Nie usuwaj ręcznie aktywnych plików WAL/SHM/journal. Po odtworzeniu wykonaj kontrolę integralności SQLite i audytu.
