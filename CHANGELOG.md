## 2026-12-21 — Automatyczne zasoby Product Factory v2
- Domyślne tworzenie paczki v2 skanuje wyłącznie katalog `products/<id>/assets/`, dołącza zwykłe pliki rekurencyjnie i odrzuca symlinki oraz obiekty specjalne.
- Zastosowano limity plików i bajtów przed wczytaniem całości do pamięci; dodano testy zagnieżdżonych zasobów i symlinków.

## 2026-12-21 — Integracja Product Factory v2 z BusinessPipeline i CLI
- Podłączono builder/verifier ZIP v2 do rzeczywistego cyklu produktu; v1 pozostał kompatybilny i niezależny.
- `index.html` musi być identyczny z artefaktem zatwierdzonym przez QA; dodatkowe pliki są przekazywane w pamięci, bez dowolnego odczytu ścieżek.
- Dodano CLI dla tworzenia i weryfikacji paczek v2 oraz testy regresji v1/v2 i manipulacji zawartością. CI dla nowego HEAD pozostaje wymagane.

## 2026-12-21 — Zapis stanu ciągłej kolejki Product Factory v2
- Zapisano SHA finalnego HEAD i identyfikatory workflow CI dla kolejnych bloków; testy pośrednie anulowane przez nowszy push nie są liczone jako PASS.
- Licznik milestone bez zmian. Następny etap to integracja v2 z BusinessPipeline/CLI i kompatybilność v1.

## 2026-12-21 — Hardening nazw zastrzeżonych manifestu v2
- Zarezerwowano manifest.json i jego warianty case-insensitive wśród plików danych; zabezpiecza to przed kolizją z wpisem kontrolnym ZIP.
- Verifier zamienia błędy typów przy nieprawidłowej strukturze wpisów na kontrolowany błąd walidacji.

## 2026-12-21 — Wieloplikowe ZIP v2: builder i verifier in-memory
- Dodano budowanie deterministycznych archiwów ZIP schema v2 z manifestem, stałymi timestampami i uprawnieniami plików 0600.
- Dodano verifier działający wyłącznie w pamięci, bez ekstrakcji; kontroluje allowlistę wpisów z manifestu, duplikaty case-insensitive, szyfrowanie, kompresję, typ pliku, rozmiary, współczynnik kompresji, SHA-256 i CRC.
- Limity archiwum: 10 MiB; 128 plików danych; 2 MiB na plik; 8 MiB łącznie; manifest 64 KiB.
- Funkcje są jeszcze niezintegrowane z BusinessPipeline i nie zastępują dotychczasowego formatu v1.
- Dodano testy round-trip, deterministyczności, nieoczekiwanych wpisów, manipulacji treścią i błędnego manifestu. CI dla końcowego commita pozostaje wymagane.

