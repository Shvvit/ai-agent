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


## 2026-12-21 — Naprawa integracji v2 po wynikach CI
- Przywrócono metody create_delivery_package_v2 i verify_delivery_package_v2 w aktualnym BusinessPipeline oraz komendy CLI, które zostały cofnięte przez operację na nieaktualnym drzewie Git.
- Ponownie podłączono automatyczne dołączanie assets z kontrolą symlinków i limitów. Dodano jawny błąd, gdy paczka v2 nie istnieje.
- CI poprzedniego commita: 907–921 testów zakończonych sukcesem, 1 test integracyjny nieudany z powodu braku metody. Nie traktować tego jako PASS.
