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

## 2026-12-21 — Stan kolejki po trzech blokach Product Factory v2
- Aktualny HEAD: 6a5b1d8264ad886cec5528917bd54cdce2cd625c; wszystkie zmiany pozostają na work/pc-first-no-model.
- CI dla pierwszego commita implementacyjnego 70d80226bd6632e3357b1a062f2a1cc3bc2c12be: workflow Astra tests, macOS i Windows installer nadal in_progress w ostatnim odczycie (run IDs 50831999978, 50832000021, 50832000007); Ubuntu 3.12/3.13, cloud integration i Windows installer verify były już PASS, pozostałe joby w toku.
- CI dla pośredniego commita abf173596dab68e1d1b12620ea2201a87424a58f zostało anulowane po następnym pushu. Dla finalnego HEAD 6a5b1d8264ad886cec5528917bd54cdce2cd625c Actions nie zwróciło jeszcze runów w chwili zapisu; wymagane pełne CI dla finalnego HEAD.
- Nie podnosić licznika milestone. Następny krok po CI: podłączyć v2 manifest/ZIP do BusinessPipeline i CLI, zachować odczyt/verify v1, dodać testy integracyjne i security. Wykonać CI dla finalnego commita integracji.


## 2026-12-21 — Integracja Product Factory v2 z cyklem produktu
- Dodano jawne metody `create_delivery_package_v2` i `verify_delivery_package_v2`; v1 zachowuje dotychczasowe API i ścieżkę pliku.
- Paczka v2 wymaga `index.html` identycznego z artefaktem zatwierdzonym przez QA; pozostałe zasoby są przekazywane jako ograniczona mapa bajtów.
- Dodano komendy CLI `/product-package-v2` oraz `/product-package-v2-verify`; API pipeline obsługuje dodatkowe pliki, CLI pakuje zatwierdzony HTML.
- Dodano testy round-trip, zgodności v1/v2, odrzucenia niezaufanego HTML, zmian artefaktu i manipulacji zasobami. CI dla nowego commita jest wymagane; milestone bez zmian.


## 2026-12-21 — Automatyczne dołączanie zasobów do ZIP v2
- Domyślne tworzenie paczki v2 dołącza pliki z `products/<id>/assets/` (rekurencyjnie), bez podążania za dowiązaniami symbolicznymi; API nadal może przyjąć jawne mapowanie bytes.
- Zasoby są ograniczone limitami manifestu (128 plików, 2 MiB na plik, 8 MiB łącznie); dodano testy zasobów zagnieżdżonych i odrzucenia symlinków.
- CLI v2 może teraz spakować dodatkowe CSS/JS/obrazy umieszczone w katalogu assets produktu. CI końcowego commita pozostaje wymagane.
