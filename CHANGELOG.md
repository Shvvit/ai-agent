\n\n## 2026-12-21 — Potwierdzenie CI integracji Product Factory v2\n- Dla końcowego commita `8146330d6430b998246c8cb2dc6ad9da79db3ce1` zakończyły się sukcesem trzy wymagane workflow: Astra tests (run 50838336254), Astra macOS compatibility tests (50838336062) i Astra Windows installer (50838336075).\n- Weryfikacja objęła commit z przywróconą integracją BusinessPipeline/CLI; poprzednie nieudane i anulowane runy nie są zaliczane.\n- Skorygowano dokumentację, która nadal opisywała ZIP v2 jako niezintegrowany.\n

## 2026-12-21 — Testy graniczne Product Factory v2 assets
- Dodano test odrzucenia zastrzeżonej nazwy manifestu w assets oraz test integralności zatwierdzonego index.html dla jawnie przekazanych plików.
- Wynik CI dla tego bloku oczekuje; nie zaliczać testów ani nie zwiększać milestone przed potwierdzeniem.


## 2026-12-23 — Korekta testu Product Factory v2 assets
- Poprawiono błędne oczekiwanie testu: `assets/MANIFEST.JSON` jest legalnym zagnieżdżonym zasobem i nie koliduje z zarezerwowanym głównym wpisem `manifest.json` ZIP.
- Nowy test sprawdza zachowanie zasobu w archiwum oraz pozytywny wynik pełnej weryfikacji paczki.
- Commit: `5db0f758b5672c82853d48330959ec23efe14729`; pełne CI oczekuje.

## 2026-12-24 — Product Factory v2 assets
- Dodano testy integracyjne pustego katalogu assets oraz zachowania zagnieżdżonych zasobów w ZIP v2.
- Weryfikacja nowego bloku oczekuje na CI dla końcowego commita; milestone bez zmian do czasu PASS.

\n\n## 2026-12-25 — Product Factory: bezpieczna lista assets
- Dodano `BusinessPipeline.list_product_assets` i CLI `/product-assets <id>` do przeglądu metadanych (ścieżka, rozmiar, SHA-256) bez wykonywania plików.
- Dodano walidację UUID/produktu, ochronę przed symlinkami i plikami specjalnymi oraz limity liczby i rozmiaru zasobów.
- Dodano testy jednostkowe/integracyjne; oczekują na pełne CI dla nowego SHA. Brak deklaracji ukończenia przed potwierdzeniem.

\n\n## 2026-12-25 — Testy graniczne listy assets
- Dodano testy limitu 128 plików i 2 MiB na plik dla bezpiecznego podglądu assets.
- Brak workflow Actions dla commita testowego; testy pozostają niezweryfikowane do czasu uruchomienia CI na aktualnym HEAD.
