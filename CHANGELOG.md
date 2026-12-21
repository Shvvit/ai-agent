\n\n## 2026-12-21 — Potwierdzenie CI integracji Product Factory v2\n- Dla końcowego commita `8146330d6430b998246c8cb2dc6ad9da79db3ce1` zakończyły się sukcesem trzy wymagane workflow: Astra tests (run 50838336254), Astra macOS compatibility tests (50838336062) i Astra Windows installer (50838336075).\n- Weryfikacja objęła commit z przywróconą integracją BusinessPipeline/CLI; poprzednie nieudane i anulowane runy nie są zaliczane.\n- Skorygowano dokumentację, która nadal opisywała ZIP v2 jako niezintegrowany.\n

## 2026-12-21 — Testy graniczne Product Factory v2 assets
- Dodano test odrzucenia zastrzeżonej nazwy manifestu w assets oraz test integralności zatwierdzonego index.html dla jawnie przekazanych plików.
- Wynik CI dla tego bloku oczekuje; nie zaliczać testów ani nie zwiększać milestone przed potwierdzeniem.
