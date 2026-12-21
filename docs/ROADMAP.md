

### ZIP v2 primitives
Biblioteczny builder/verifier ZIP v2 jest dostępny i ma testy round-trip oraz tamper checks. Następny krok to podłączenie go do rzeczywistego cyklu produktu i zachowanie weryfikacji paczek v1; nie traktować samego API jako ukończonej fabryki.

### Naprawa integracji v2
Ponownie przywrócono metody pipeline i komendy CLI po wykryciu regresji w CI. Następny etap: pełny zielony CI na aktualnym HEAD oraz rozszerzenie generatora/podglądu o zarządzanie assets.
