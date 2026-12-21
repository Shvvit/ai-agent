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

## 2026-12-21 — Stan końcowy kolejki integracji v2 (przed CI)
- HEAD implementacji: 9029ab7320a9a41c53a51eed26eed1588b65998a na branchu work/pc-first-no-model.
- Zintegrowano osobne API tworzenia/weryfikacji ZIP v2 z BusinessPipeline, zachowując ścieżkę v1.
- CLI: /product-package-v2 i /product-package-v2-verify; domyślne tworzenie dołącza pliki z products/<id>/assets/ z kontrolą symlinków i limitów.
- Testy dodane do tests/test_delivery_package.py: round-trip wieloplikowy, zgodność v1, odrzucenie HTML niezatwierdzonego przez QA, zmienionego artefaktu, manipulacji zasobami, brakującej paczki, symlinków i automatycznego zbierania zasobów.
- CI dla poprzedniego commita 2cd62eb0dfbb40caeab99ec180d681ea12e3094e: Astra tests zakończone sukcesem (Ubuntu/Windows Python 3.12/3.13 + cloud-integration); macOS i Windows installer były w toku w ostatnim odczycie.
- CI dla implementacji 9029ab7320a9a41c53a51eed26eed1588b65998a: uruchomione workflow Astra tests 50833232288, macOS 50833232280 i Windows installer 50833232243; w chwili zapisu status pending, bez jobów dostępnych do inspekcji.
- Nie wykonano lokalnego pytest; nie podnosić milestone i nie deklarować ukończenia dopóki workflow dla końcowego HEAD nie zakończą się sukcesem.
- Następny krok: sprawdzić pełne CI dla końcowego commita; naprawić ewentualne błędy. Potem rozszerzyć generator/podgląd produktu o bezpieczne zarządzanie assets, jeśli CI potwierdzi integrację.

- Dodatkowy test zabezpieczeń: symlink katalogu zagnieżdżonego w assets jest odrzucany. Końcowy testowy commit uruchomi workflow dla zmian kodu/testów; statusy muszą zostać sprawdzone przed podniesieniem milestone.

## 2026-12-21 — CI gate dla integracji ZIP v2
- Commit zawierający implementację oraz testy: 71b0300748a4381a303bae72738ed3d50062d68a.
- Workflow uruchomione dla tego SHA: Astra tests 50833433221, macOS compatibility 50833433293, Windows installer 50833433188.
- Ostatni odczyt: wszystkie trzy workflow mają status pending; endpoint jobs zwraca pustą listę, więc nie ma jeszcze logów ani wyników testów.
- Testy z poprzedniego, wcześniejszego SHA 2cd62eb0dfbb40caeab99ec180d681ea12e3094e zakończyły się sukcesem na Ubuntu/Windows Python 3.12/3.13 i cloud-integration, ale nie obejmują nowej integracji v2.
- Nie deklarować testów integracji v2 jako zaliczonych. Milestone bez zmian. Po wznowieniu sprawdzić wyłącznie te trzy runy i naprawić ewentualne niepowodzenia.

- Rozszerzono pokrycie limitów: test wymusza odrzucenie przekroczenia 128 wpisów jeszcze przed zbudowaniem archiwum. Ten commit zawiera równocześnie kod testowy i zapis stanu; nie wykonywać kolejnego pushu przed zakończeniem jego workflow, aby nie anulować CI.

## 2026-12-21 — Naprawa regresji integracji Product Factory v2
- CI commita 568e30d wykazało jeden błąd we wszystkich macierzach Python: metoda create_delivery_package_v2 nie była obecna w finalnym pliku pipeline. Przyczyną była późniejsza operacja tworzenia drzewa Git oparta na nieaktualnym tree SHA, która cofnęła część wcześniej dodanych zmian. CLI również utraciło komendy v2.
- Przywrócono metody pipeline i CLI na podstawie commita, w którym implementacja była obecna; ponownie dodano bezpieczne zbieranie zasobów z assets, kontrolę symlinków i limitów oraz jawny komunikat dla brakującej paczki.
- Nie podnosić milestone. Następny commit uruchomi CI na pełnym, aktualnym drzewie; zweryfikować pełne macierze i testy.
