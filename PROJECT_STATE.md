## 2026-12-21 — Product Factory v2: fundament manifestu wieloplikowego
- HEAD bazowy przed zmianą: 04ad9e690e7e4df17045a06c7aa43a9971532fb3 na work/pc-first-no-model.
- Dodano business.delivery_manifest: deterministyczny manifest schema v2 z path/size/SHA-256 oraz ścisły verifier.
- Granice zasobów: 128 plików, 2 MiB/pliku, 8 MiB łącznie; ścieżki są walidowane jako względne POSIX, z odrzuceniem traversal, separatorów Windows, znaków sterujących i kolizji case-insensitive.
- Dodano tests/test_delivery_manifest.py. Testy lokalne nie zostały uruchomione; oczekuje się na pełne GitHub Actions dla commita tej zmiany.
- Kompatybilność: obecny pipeline i paczki schema v1 pozostają bez zmian. Nowy moduł jest fundamentem, jeszcze nie zintegrowaną ścieżką generowania wieloplikowej strony.
- Następny blok po zakończeniu CI: dodać bezpieczny builder wieloplikowego workspace bundle korzystający z manifestu, potem integrację create/verify ZIP z obsługą v1/v2 i regresje traversal/duplikatów/symlinków/limitów kompresji.
- Nie podnosić licznika milestone przed potwierdzeniem testów CI i integracji; nie uznawać Product Factory ani Astra City za kompletne.

