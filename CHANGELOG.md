## 2026-12-21 — Fundament manifestu wieloplikowego Product Factory v2
- Dodano niezależny, deterministyczny builder manifestu schema v2 dla zestawu plików przekazanych jako bytes.
- Manifest zapisuje względne ścieżki POSIX, rozmiary i SHA-256; weryfikacja wymaga dokładnej zgodności członkostwa, kolejności kanonicznej i sum.
- Limity: 128 plików, 2 MiB na plik i 8 MiB łącznie; odrzucane są traversal, ścieżki absolutne, separatory Windows, segmenty puste/kropkowe, znaki sterujące i kolizje case-insensitive.
- Moduł nie czyta ścieżek, nie rozpakowuje ZIP i nie zmienia formatu obecnych paczek v1. Integracja z pipeline i weryfikatorem ZIP pozostaje następnym blokiem.
- Dodano testy granic, deterministyczności, manipulacji manifestem i ścieżek.
- Testy lokalne nie zostały uruchomione; CI końcowego commita jest wymagane przed zaliczeniem milestone.

