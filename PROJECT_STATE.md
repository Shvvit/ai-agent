## 2026-12-21 — Product Factory v2: builder i verifier ZIP
- Rozpoczęto następny blok przed zakończeniem CI poprzedniego commita, zgodnie z kolejką ciągłą.
- Dodano business.delivery_zip: deterministyczne ZIP v2 oraz verifier in-memory bez rozpakowywania do workspace.
- Verifier wymaga dokładnej zgodności wpisów z manifestem, odrzuca duplikaty case-insensitive, szyfrowanie, katalogi, symlinki/pliki specjalne, nieobsługiwane metody kompresji, nadmierny rozmiar i podejrzany współczynnik kompresji; sprawdza SHA-256 i CRC.
- Dodano tests/test_delivery_zip.py. Nie wykonano testów lokalnych.
- Ograniczenie: builder/verifier są fundamentem bibliotecznym, nie są jeszcze podłączone do BusinessPipeline/CLI; istniejące paczki v1 pozostają bez zmian.
- Następny krok: integracja v1/v2 w BusinessPipeline z zachowaniem backward compatibility oraz testy regresji na rzeczywistym przepływie produktu. Nie podnosić milestone przed pełnym CI.


## 2026-12-21 — Korekta granicy manifestu ZIP v2
- Zarezerwowano nazwę `manifest.json` (także warianty różniące się wielkością liter), aby plik użytkownika nie kolidował z manifestem kontrolnym archiwum.
- Verifier ZIP normalizuje TypeError z uszkodzonych struktur manifestu do kontrolowanego błędu walidacji.
- Korekta jest częścią bieżącego bloku; wymagane CI dla końcowego HEAD.
