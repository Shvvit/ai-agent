## Product Factory v2 — aktualny stan

Builder i verifier ZIP v2 są zintegrowane z BusinessPipeline oraz CLI. Dostępne są osobne komendy tworzenia i weryfikacji, automatyczne zbieranie zasobów z katalogu produktu z ochroną przed symlinkami i limitami oraz zachowana ścieżka v1.

### Następny blok: asset workflow i odbiór produktu
1. Zweryfikować granice ścieżek, katalogów, nazw i limitów dla automatycznie zbieranych assets.
2. Dodać testy regresji dla pustego katalogu assets, zagnieżdżonych katalogów, kolizji nazw i zmiany zasobu pomiędzy QA a pakowaniem.
3. Ujednolicić podgląd/listę zasobów z pipeline i CLI bez wykonywania plików użytkownika.
4. Uruchomić pełne CI dla końcowego SHA; nie zwiększać milestone przy niepełnym lub nieudanym CI.

ZIP v2 pozostaje lokalnym eksportem. Automatyczna wysyłka, publikacja i produkcyjne wdrożenie są poza zakresem.

### Bieżące zabezpieczenia assets
Dodano testy dla kolizji zastrzeżonego manifestu i podmiany zatwierdzonego HTML w jawnej mapie plików. Oczekują na pełne CI. Kolejne przypadki: pusty katalog assets, zagnieżdżone pliki i stabilność pakowania.


### Korekta testu granicy manifestu — 2026-12-23
Logi CI wykazały błędne założenie testu: zasób `assets/MANIFEST.JSON` nie jest kolizją z głównym wpisem ZIP `manifest.json`. Test zmieniono na weryfikację poprawnego zachowania zagnieżdżonego zasobu i końcowej weryfikacji paczki. Po CI PASS kontynuować przypadki pustych assets, głębokich katalogów, nazw kolizyjnych i stabilności pakowania.

### Odbiór assets ZIP v2 — kolejny przyrost
- [x] Udokumentować semantykę pustego katalogu i ścieżek zagnieżdżonych.
- [x] Potwierdzić testy pustego i zagnieżdżonego assets w pełnym CI dla kodu commita `3a518b6`.
- [ ] Dodać stabilny test integralności przy zmianie zasobu w trakcie przygotowywania paczki, jeśli da się wymusić deterministycznie.
- [ ] Kontynuować odbiór kolejnych modułów Product Factory.


### Stabilność snapshotu assets — 2026-12-25
- [x] Zdefiniować kontrakt: paczka wykorzystuje spójne bajty assets przechwycone podczas odczytu.
- [ ] Potwierdzić test regresji snapshotu w pełnym CI.
- [ ] Kontynuować pełny odbiór Product Factory i pozostałych modułów; nie podnosić oceny ukończenia bez kompletnych kryteriów.


### Granice automatycznego zbierania assets — 2026-12-25
- [x] Potwierdzić stabilny snapshot bajtów assets podczas budowania ZIP v2 w pełnym CI (commit `57b9a51`).
- [ ] Potwierdzić odrzucanie assets przekraczających 2 MiB na plik i 8 MiB łącznie.
- [ ] Potwierdzić odrzucanie zagnieżdżonych symlinków, kolizji case-insensitive i plików specjalnych.
- [ ] Po pełnym CI kontynuować odbiór całego Product Factory: scenariusz od utworzenia produktu do zweryfikowanego pakietu i dokumentacji przekazania.


### Kolizje ścieżek assets — 2026-12-25
- [x] Dodać wykrywanie kolizji case-insensitive w collectorze ZIP v2 i podglądzie assets.
- [ ] Potwierdzić poprawkę pełnym CI na Windows, Linux i macOS dla nowego SHA.


## Orkiestracja specjalistów — 2026-12-25

- [x] Dodać równoległe wykonywanie maksymalnie trzech niezależnych specjalistów.
- [x] Ograniczyć równoległość do agentów bez narzędzi i bez rekurencyjnej delegacji.
- [x] Zachować kolejność wyników, limity wejścia/wyjścia i bezpieczne błędy.
- [ ] Potwierdzić nową ścieżkę pełnym CI na Windows, Linux i macOS.
- [ ] Dodać trwały stan orkiestracji i niezależne limity/model routing per rola.
