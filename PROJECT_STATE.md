

## 2026-12-29 — Potwierdzenie CI dla poprawki SQLite
- Kodowy checkpoint: `a0548c8e747564a1a4e4e8fe6cf81244710ed1a8` na gałęzi `work/pc-first-no-model`. Poprawka `AgentRunStore` (`741b7b6`) zamyka wszystkie uchwyty SQLite w `finally`; `a0548c8` dodaje brakujący import `closing` w teście migracji.
- Pierwsze CI na poprzednim checkpointcie `747f53f` ujawniło `NameError: closing` w dwóch testach `tests/test_automation_business_budget.py`. Import został dodany w `a0548c8`; ponowne CI na dokładnym kodowym SHA zakończyło się PASS.
- GitHub Actions: Astra tests push run `52589000771` PASS (Ubuntu/Windows, Python 3.12/3.13, Cloud/PostgreSQL, demo product); Astra tests PR run `52589009402` PASS; Windows installer push run `52589000988` PASS; Windows installer PR run `52589009425` PASS. macOS push run `52589000892`: Python 3.12 PASS, Python 3.13 QUEUED; macOS PR run `52589009445` oczekuje w kolejce. Nie oznaczać macOS 3.13 jako PASS.
- Pobrany source bundle dla dokładnego SHA `a0548c8` i lokalny pełny zestaw: `1399 passed, 27 skipped, 0 failed`, `-W error::ResourceWarning`, Python 3.13.5. Zero ostrzeżeń ResourceWarning. 19 testów PostgreSQL pominięto lokalnie bez `DATABASE_URL`; 8 testów Windows-only pominięto na Linux.
- Dodatkowe kontrole: `compileall`, `node --check web/panel.js`, `check_project_stages.py`, `check_module_catalog.py` PASS. CI dependency audit: brak znanych podatności w audytowanych zależnościach; `astra-ai 0.2.0` pominięto, ponieważ pakiet nie jest opublikowany na PyPI.
- `pip check` lokalnie wykrywa konflikt globalnego środowiska `moviepy 2.2.1`/`pillow 12.3.0`; pakiety nie są zależnościami projektu. Lokalny pomiar coverage sprzed poprawki: 72%; niskie pokrycie desktop UI (14%), CLI (9%), Cloud API (59%) i BusinessPipeline (62%) wymaga dalszych testów.
- Etap 17 pozostaje IN PROGRESS: macOS 3.13 CI w kolejce, brak pełnych E2E/adversarial, pomiarów wydajności i odbioru na docelowym PC. Etap 18 pozostaje BLOCKED przez odbiór właścicielski, PostgreSQL restore/RPO/RTO, dane prawne/prywatności i decyzje wdrożeniowe.
- Nie wykonano merge, deploy, release, aktywacji usług ani płatności.


## 2026-12-29 — Stan po poprawce SQLite i ograniczenia CI
- Aktualny HEAD gałęzi `work/pc-first-no-model`: `25e482e55039bcbf9808ed67697a662536029002`; commit `741b7b6ab29b04924aed4581c41c5c127f5aae9f` zawiera naprawę cyklu życia SQLite i testy regresyjne, a `25e482e` doprecyzowuje typ zwracany przez fabrykę połączeń.
- Dla źródła z tych commitów lokalny pełny zestaw na Python 3.13.5: `1399 passed, 27 skipped, 0 failed`, z `-W error::ResourceWarning`; zero ostrzeżeń ResourceWarning. `compileall`, `node --check web/panel.js`, walidator trackera i walidator katalogu modułów PASS.
- GitHub Actions nie zwrócił żadnych runów push ani pull_request dla commitów `741b7b6` i `25e482e`. Dostępne narzędzia GitHub w tej sesji nie udostępniają `workflow_dispatch`; nie można więc uruchomić nowego CI z tego środowiska. Wcześniejsze PASS dla SHA `c87c2b1` nie walidują późniejszych zmian.
- Etap 17 pozostaje IN PROGRESS do czasu CI dla aktualnego kodu oraz testów Windows/macOS/PostgreSQL na nowym SHA. Etap 18 pozostaje BLOCKED przez odbiór właścicielski, restore/RPO/RTO, dane prawne/prywatności i decyzje wdrożeniowe.
- `pip check` nadal zgłasza konflikt globalnego środowiska `moviepy 2.2.1`/`pillow 12.3.0`; pakiety nie są zależnościami projektu. Lokalny `pip-audit` nie jest zainstalowany.
- Nie wykonano merge, deploy, release, aktywacji usług ani płatności.


## 2026-12-29 — Naprawa cyklu życia połączeń SQLite i regresja ResourceWarning
- Na podstawie sanitizowanego source bundle HEAD `c87c2b1d7b68d504a5ddcf7fdf3c4d5b397a607b` zidentyfikowano, że `AgentRunStore` używał kontekstowego managera sqlite3, który zatwierdza/wycofuje transakcję, ale sam nie zamyka połączenia. Dodano jawny kontekst `_connection()` z `finally: close()` i regresję sprawdzającą zamknięcie uchwytu.
- Testy pomocnicze, które otwierały połączenia SQLite przez `with sqlite3.connect(...)`, zmieniono na jawne `contextlib.closing` połączone z kontekstem transakcji. Poprawiono także jedno bezpośrednie, niezamykane połączenie w teście pamięci.
- Lokalny pełny zestaw po poprawce: `1399 passed, 27 skipped, 0 failed`, uruchomiony z `-W error::ResourceWarning`; brak ostrzeżeń ResourceWarning. Python 3.13.5. 19 pominiętych testów PostgreSQL wymaga lokalnego `DATABASE_URL`; 8 testów platformowych jest Windows-only i pominiętych na Linux.
- `compileall`, `node --check web/panel.js`, `check_project_stages.py` i `check_module_catalog.py` PASS. CI dla nowego commita z poprawką wymaga potwierdzenia po push.
- `pip check` wykrywa konflikt globalnego środowiska: zainstalowany `moviepy 2.2.1` wymaga `pillow<12`, podczas gdy środowisko ma `pillow 12.3.0`. Żaden z tych pakietów nie jest zależnością projektu w `pyproject.toml`; nie zmieniano zależności projektu w celu maskowania konfliktu środowiska. Lokalny `pip-audit` nie jest zainstalowany.
- Pomiar coverage przed poprawką: 72% łącznie; niskie pokrycie pozostaje w desktop UI (14%), CLI (9%), Cloud API (59%) i BusinessPipeline (62%). To istotny dalszy obszar testów, nie dowód braku funkcji.
- Nie wykonano merge, deploy, release, aktywacji usług ani płatności.


## 2026-12-29 — Audyt wznowienia, CI i lokalna weryfikacja dokładnego HEAD
- Zweryfikowany branch: `work/pc-first-no-model`; repozytorium: `Shvvit/ai-agent`; wejściowy HEAD: `c87c2b1d7b68d504a5ddcf7fdf3c4d5b397a607b`. PR #4 pozostaje otwarty i niescalony; master nie był modyfikowany.
- GitHub Actions dla dokładnego SHA: Astra tests push run `52398650821` PASS (Linux/Windows, Python 3.12/3.13, Cloud/PostgreSQL, demo package); Windows installer push run `52398650822` PASS; macOS PR run `52398654803` PASS (Python 3.12/3.13). Push macOS run `52398650769` miał Python 3.12 PASS i Python 3.13 CANCELLED; pełna macOS macierz przeszła w PR run dla tego samego SHA.
- Pobrano sanitizowany source bundle z artefaktu CI dla SHA `c87c2b1` i wykonano lokalny pełny zestaw na Python 3.13.5: `1398 passed, 27 skipped, 0 failed`. 19 testów PostgreSQL pominięto z powodu braku lokalnego `DATABASE_URL`; 8 testów specyficznych dla Windows pominięto na Linux. PostgreSQL/Cloud jest potwierdzony dedykowanym jobem CI.
- Dodatkowo: `compileall` PASS; `node --check web/panel.js` PASS. `pip-audit` nie jest zainstalowany w lokalnym środowisku; wynik audytu zależności należy opierać na jobie CI, nie na lokalnym uruchomieniu.
- Skorygowano nieaktualny tracker 18 etapów: testy Cloud messaging i UI mają teraz dowód CI na dokładnym SHA. Etap 17 pozostaje IN PROGRESS z powodu brakujących pomiarów wydajności, pełnego E2E, testów adversarial i odbioru na docelowym PC. Etap 18 pozostaje BLOCKED przez odbiory właścicielskie, restore/RPO/RTO, dane prawne/prywatności i decyzje wdrożeniowe.
- Nie podano zbiorczego procentu: brak zatwierdzonego modelu wag dla 18 etapów. Nie wykonano merge, deploy, release, aktywacji usług ani płatności.


## 2026-12-21 — Odbiór CI integracji Product Factory v2 i wznowienie kolejki
- Zweryfikowany branch: `work/pc-first-no-model`; repozytorium: `Shvvit/ai-agent`; nie zmieniano master ani nie wykonywano merge/deploy.
- HEAD przed dokumentacyjną korektą: `8146330d6430b998246c8cb2dc6ad9da79db3ce1` (`fix(product-factory): restore v2 pipeline and CLI integration`).
- CI tego SHA: Astra tests run `50838336254` — completed/success; Astra macOS compatibility tests run `50838336062` — completed/success; Astra Windows installer run `50838336075` — completed/success. Łącznie wszystkie trzy wymagane workflow PASS.
- Integracja v2 z BusinessPipeline/CLI oraz zachowanie v1 są potwierdzone przez końcowy CI. Nie wykonano lokalnego pytest w tym środowisku; wynik CI jest źródłem potwierdzenia testów.
- Dokumentacja ARCHITECTURE, MODULE_CATALOG i ROADMAP została skorygowana: usuwa nieaktualne stwierdzenia o braku integracji. README uzupełniono o komendy v2.
- Licznik milestone pozostaje bez zmian: w istniejącym pliku nie ma jednoznacznego, trwałego pola licznika, więc nie dopisano arbitralnej wartości.
- Następny blok kolejki: asset workflow i odbiór produktu — testy pustego assets, katalogów zagnieżdżonych, kolizji nazw, granic ścieżek oraz niezmienności zasobów pomiędzy QA i pakowaniem; potem pełne CI dla finalnego SHA.
- Brak zgody na zewnętrzne modele/usługi, płatności, wysyłkę ofert, produkcyjne wdrożenie i zmianę gałęzi pozostaje bez zmian.


## 2026-12-21 — Blok testów granicznych assets ZIP v2
- Po potwierdzeniu CI integracji i korekcie dokumentacji rozpoczęto następny blok kolejki.
- Dodano test integracyjny odrzucający zastrzeżoną nazwę manifestu w zasobach użytkownika (case-insensitive) oraz test odrzucający podmianę index.html w jawnie przekazanej mapie plików.
- Testy są zapisane, ale nie są jeszcze zaliczone. Wymagane pełne CI dla commita z tymi testami; milestone bez zmian do czasu PASS.
- Następny krok: jeśli CI przejdzie, rozszerzyć testy na puste assets i zagnieżdżone katalogi; jeśli nie przejdzie, naprawić przyczynę i ponowić CI.


## 2026-12-23 — Korekta testu granicy manifestu w assets
- Zweryfikowano aktualny HEAD gałęzi: `577cf5902a0c402d66e3eec3e8a947e5b45a82fd`; branch pozostaje `work/pc-first-no-model`.
- Odczytano logi trzech workflow z 21.12.2026. Przyczyna wspólnej porażki: test `test_delivery_package_v2_rejects_reserved_manifest_asset_name` oczekiwał wyjątku dla `assets/MANIFEST.JSON`, ale nazwa ta jest zagnieżdżonym zasobem i nie koliduje z głównym wpisem `manifest.json` ZIP. Walidator manifestu poprawnie rezerwuje dokładnie ścieżkę główną `manifest.json` (case-insensitive).
- Zmieniono test na pozytywny test integracyjny: zagnieżdżony `assets/MANIFEST.JSON` ma być zachowany jako zasób, a wygenerowana paczka ma przejść weryfikację. Nie osłabiono walidatora ani asercji integralności.
- Commit korekty: `5db0f758b5672c82853d48330959ec23efe14729`. CI dla tego SHA oczekuje; milestone bez zmian.
- Następny krok: sprawdzić pełne CI dla `5db0f758`; przy PASS przejść do testów pustych i zagnieżdżonych assets, kolizji case-insensitive oraz stabilności QA/pakowania. Przy FAIL odczytać logi i naprawić przyczynę.
- Nie wykonano lokalnego pytest w tym środowisku. Nie zmieniano master, nie scalano, nie wdrażano, nie aktywowano usług ani płatności.

## 2026-12-23 — Stan końcowy wykonania
- Dokumentacja korekty została zapisana w commitach `9dd84e6`, `58c4087`, `b211eb2` i `f778a55`; commit bez zmian w drzewie `d18bf7ee975467024d18d29ccba87d626ce503d7` ustanawia SHA końcowy do CI.
- Końcowy HEAD zweryfikowany na gałęzi `work/pc-first-no-model`: `d18bf7ee975467024d18d29ccba87d626ce503d7`.
- CI dla końcowego SHA: Astra tests run 51449978208 oraz Astra macOS compatibility tests run 51449978149 — oba oczekują (status pending w ostatnim odczycie 2026-12-23). Windows installer nie pojawił się dla końcowego SHA. Nie deklarować bloku jako zaliczonego i nie zwiększać milestone przed potwierdzonymi wynikami wymaganych workflow.
- Następny krok: odczytać status obu runów i sprawdzić, czy workflow Windows installer został uruchomiony; jeżeli nie, potwierdzić przyczynę konfiguracji workflow i uruchomić testy końcowego SHA w dostępny sposób. Po CI PASS kontynuować zaplanowane testy pustych/zagnieżdżonych assets.

## 2026-12-24 — Kontynuacja odbioru assets ZIP v2
- Zweryfikowany branch: `work/pc-first-no-model`; HEAD wejściowy: `db9860d1f14bbf623b34c3205cea32ba6d340395`.
- CI dla HEAD wejściowego: Astra tests run 51450025640 — PASS (Ubuntu/Windows, Python 3.12/3.13, PostgreSQL, package smoke-test, pip-audit); macOS compatibility run 51450025662 — PASS (Python 3.12/3.13).
- Windows installer workflow nie uruchomił się dla dokumentacyjnego HEAD, ponieważ jego ścieżki `paths` nie obejmują zmian dokumentacji. Ostatni pełny Windows installer PASS: run 51449910100 dla kodowego SHA `5db0f758b5672c82853d48330959ec23efe14729`. Bieżący blok dodaje wyłącznie testy i dokumentację; kolejny commit testowy uruchomi ponownie Windows workflow.
- Rozpoczęty blok testów assets: pusta przestrzeń assets ma zachować poprawną paczkę z samym zatwierdzonym `index.html`; zagnieżdżone katalogi mają zachować ścieżki względne i zawartość.
- Nie zwiększono milestone. Nowe testy wymagają pełnego CI na końcowym SHA, w tym Windows installer.
- Następny krok po PASS: zbadać i dodać test dla zmiany zasobu w trakcie budowania (jeśli możliwy bez niestabilnych testów), następnie kontynuować kolejkę modułów Product Factory.
- Brak lokalnego środowiska uruchomieniowego w tej sesji; weryfikacja wykonana przez GitHub Actions. Nie zmieniano master, nie scalano, nie wdrażano ani nie wykonywano operacji płatnych.

## 2026-12-24 — Punkt wznowienia po dodaniu testów assets
- Commit testów i dokumentacji: `9ac8d6d8f9cb30f9e0e3432af404ff185fd0bbe7`; HEAD gałęzi został potwierdzony jako ten SHA.
- Dodano dwa testy: pusty katalog assets (paczka zawiera wyłącznie zatwierdzony index.html i manifest) oraz zagnieżdżona ścieżka assets z kontrolą bajtów i końcową weryfikacją ZIP.
- Zaktualizowano PROJECT_STATE, CHANGELOG oraz dokumentację architektury, katalogu modułów i roadmapy.
- Po zapisie commita przez Git Data API nie pojawiły się żadne workflow runs dla SHA `9ac8d6d8f9cb30f9e0e3432af404ff185fd0bbe7`; odczyt listy Actions potwierdził brak uruchomień. Poprzednie PASS dla Astra tests i macOS dotyczą SHA `db9860d1f14bbf623b34c3205cea32ba6d340395`, a nie nowego testowego SHA. Windows installer PASS dotyczy starszego kodowego SHA `5db0f758b5672c82853d48330959ec23efe14729`.
- Nie można uruchomić workflow_dispatch w dostępnych narzędziach tej sesji (dostępne są wyłącznie odczyty workflow); nie można więc potwierdzić nowych testów ani zaliczyć bloku. Milestone bez zmian.
- Następny krok: wywołać GitHub Actions `workflow_dispatch` dla `tests.yml`, `macos-tests.yml` i `windows-installer.yml` na gałęzi `work/pc-first-no-model`; sprawdzić pełne wyniki i naprawić ewentualne regresje. Dopiero po PASS kontynuować kolejkę.
- Brak lokalnego pytest/środowiska wykonawczego w tej sesji. Nie zmieniano master, nie scalano, nie wdrażano ani nie wykonywano płatności/usług zewnętrznych.



## 2026-12-25 — Audyt wznowienia i bezpieczna lista assets
- Zweryfikowany branch: `work/pc-first-no-model`; HEAD wejściowy: `7e45fadb4edb0cec365b706bc94d8e9eb5952d41`; tree SHA pobrany z obiektu tego commita: `3b613f42e0363c301d2550a5a65b7374f7130ed2`.
- Najnowsze CI dla HEAD wejściowego: Astra tests run `51675414566` PASS (Windows/Ubuntu Python 3.12/3.13, cloud integration i source bundle); macOS compatibility run `51675414514` PASS (Python 3.12/3.13). Workflow Windows installer nie został uruchomiony dla dokumentacyjnego HEAD; workflow ma filtr ścieżek i ręczne workflow_dispatch, ale dostępne narzędzia GitHub w tej sesji nie udostępniają dispatch. Ostatni wcześniejszy installer PASS nie jest dowodem dla obecnego SHA.
- Katalog modułów zawiera 14 obszarów; jawne luki obejmują m.in. AI Gateway wyłączony, Product Factory bez generatora pełnych aplikacji/sklepów, Cloud bez potwierdzonego wdrożenia i manualny odbiór Stage 3 na docelowym PC.
- Implementowany blok: bezpieczna lista metadanych zasobów produktu w BusinessPipeline i komenda CLI `/product-assets`; limity 128 plików, 2 MiB/pliku i 8 MiB łącznie, odrzucanie symlinków i plików specjalnych.
- Dodano testy listowania, pustego katalogu, symlinków i nieznanego/niepoprawnego identyfikatora. Testy nie są zaliczone do czasu zielonego CI dla commita z tym kodem.
- Następne kroki: sprawdzić końcowy CI (w tym uruchomienie instalatora przez workflow_dispatch lub równoważny dowód), następnie kontynuować brakujące elementy Product Factory i pozostałe moduły według katalogu. Nie podnosić procentu ukończenia na podstawie samego kodu.
- Nie wykonano lokalnego pytest; dostępne środowisko nie ma checkoutu repozytorium. Nie zmieniano master, nie scalano, nie wdrażano i nie wykonywano operacji płatnych.



## 2026-12-25 — Aktualizacja punktu wznowienia po testach limitów assets
- Końcowy HEAD roboczego bloku: `2dd75cb977c0fa239c3f72531e7f9b01625f6cbd` na branchu `work/pc-first-no-model`.
- Blok obejmuje `BusinessPipeline.list_product_assets`, CLI `/product-assets <id>`, katalog modułów, README, architekturę, katalog modułów, roadmapę i changelog.
- Dodano 6 testów: posortowane metadane SHA-256, pusty katalog, symlink, nieznany produkt, nieprawidłowy UUID, limit 128 plików i limit 2 MiB na plik (łącznie 7 testów? Uwaga: zestaw obejmuje 6 funkcji testowych; test limitów plików i rozmiaru są dodatkowymi dwoma testami względem czterech wcześniejszych).
- CI dla SHA `cf49bb56b75a5fc6b3f2d20c09840a67c972d6f8` i `2dd75cb977c0fa239c3f72531e7f9b01625f6cbd` nie zwróciło żadnych runów; nie ma potwierdzenia wykonania nowych testów. Dostępne narzędzia nie oferują workflow_dispatch ani lokalnego checkoutu/test runnera. Nie oznaczać bloku jako zaliczonego.
- Wcześniejszy CI PASS dla SHA `7e45fadb4edb0cec365b706bc94d8e9eb5952d41` pozostaje ważny wyłącznie dla tego SHA i nie jest dowodem dla nowego kodu.
- Rzeczywista blokada: uruchomienie Actions dla aktualnego HEAD. Należy wznowić od uruchomienia `Astra tests`, `Astra macOS compatibility tests` i `Astra Windows installer` na aktualnej gałęzi, sprawdzić logi/artefakty, poprawić błędy i dopiero wtedy kontynuować implementację zmian wymagających testów.



## 2026-12-25 — Odbiór listy assets i końcowy CI
- Zweryfikowany commit kodu: `3a518b66a0978f03ab129e7e64cef95c64030a43` na `work/pc-first-no-model`.
- Astra tests run `51843741319`: completed/success; Ubuntu i Windows, Python 3.12/3.13, cloud integration i source bundle — PASS.
- Astra macOS compatibility run `51843741351`: completed/success; Python 3.12/3.13 — PASS.
- Astra Windows installer run `51843741283`: completed/success; pełna weryfikacja, build instalatora, smoke test uruchomienia, instalacji i deinstalacji z ochroną danych użytkownika — PASS. Artefakt `AstraAI-Windows-Setup-3a518b66a0978f03ab129e7e64cef95c64030a43`, 20,319,685 bajtów.
- Wcześniejsze runy dla SHA `2dd75cb` i `dffef53` zakończyły się błędem składni z powodu dosłownego `\
` w CLI i separatorze testów. Oba miejsca poprawiono w kolejnych commitach; końcowy SHA `3a518b6` przeszedł wszystkie trzy wymagane workflow.
- Blok bezpiecznej listy assets jest zaliczony: metadane SHA-256, pusty katalog, symlink, nieznany/nieprawidłowy identyfikator, limit liczby plików i rozmiaru pojedynczego pliku pokryte testami. API nie wykonuje plików i odrzuca pliki specjalne.
- Katalog modułów: 14 obszarów — 1 `ready_local`, 12 `partial`, 1 `disabled`. To statusy gotowości modułów, nie procent ukończenia całego produktu.
- Pozostałe główne bramki: generator pełnych aplikacji/sklepów, AI Gateway (pozostaje wyłączony bez osobnej zgody), pełne E2E przeglądarki/desktopu, adversarial security, pełny restore rehearsal, ręczny odbiór na docelowym PC, gotowość prawna/prywatności oraz wdrożenie tylko po osobnej autoryzacji.
- Następny blok kolejki: deterministyczny test snapshotu assets w trakcie pakowania, potem dalszy audyt i domknięcie Product Factory oraz CRM/Cloud zgodnie z katalogiem. Nie deklarować 100% przed spełnieniem wszystkich kryteriów i ręcznych bramek.
- Nie wykonywano deployu, aktywacji modeli, płatności ani kontaktu z klientami.


## 2026-12-25 — Test stabilności snapshotu assets
- Potwierdzony HEAD wejściowy: `7128628c2b6bf4003f0c8dcee7c8da373978ce98`; wszystkie wymagane workflow dla tego SHA zakończone sukcesem: Astra tests `51844394359`, macOS compatibility `51844394315`.
- Poprawiono formatowanie wcześniejszych wpisów PROJECT_STATE/CHANGELOG i dwóch dokumentów architektury: sekwencje dosłowne `\\n` zamieniono na rzeczywiste podziały wierszy.
- Dodano test kontraktu snapshotu: po odczytaniu assets do pamięci, zmiana pliku na dysku przed serializacją ZIP nie zmienia bajtów już przechwyconych do paczki; verifier potwierdza integralność archiwum.
- Test oczekuje na CI dla nowego SHA. Nie uznawać za zaliczony przed pełnym PASS. Milestone bez zmian.
- Następny krok: pełny CI; potem sprawdzić, czy workflow instalatora Windows uruchamia się dla zmian testowych. Kontynuować audyt Product Factory i pozostałych modułów według katalogu.
- Bez deployu, aktywacji modeli/usług płatnych, płatności i kontaktu z klientami.


## 2026-12-25 — Odbiór stabilności snapshotu ZIP v2 i kolejny blok granic assets
- Zweryfikowany HEAD: `57b9a51fee09a5df6f8a523f21faac393ecccdec` na branchu `work/pc-first-no-model`; aktualne tree SHA pobrane bezpośrednio z obiektu commita: `de50c7df0cf233958f31a12dab9895fc2d0baa78`.
- Astra tests run `51844855244`: completed/success; Ubuntu i Windows, Python 3.12/3.13, cloud integration, source bundle, kompilacja, test suite, build/smoke i audit — PASS.
- macOS compatibility run `51844855166`: completed/success; Python 3.12/3.13 — PASS.
- Windows installer run `51844855227`: completed/success; verify, build, smoke-test instalacji/deinstalacji i kontrola zachowania danych użytkownika — PASS. Artefakt `AstraAI-Windows-Setup-57b9a51fee09a5df6f8a523f21faac393ecccdec` (20,318,031 bajtów).
- Test stabilności snapshotu assets (zmiana pliku po odczycie, przed budową ZIP) przeszedł wszystkie trzy wymagane workflow. Blok snapshotu jest zaliczony.
- Następny blok testowy: granice zbierania assets przez pipeline — przekroczenie 2 MiB na plik, przekroczenie 8 MiB łącznie, symlink w zagnieżdżonym katalogu, kolizja ścieżek case-insensitive oraz plik specjalny FIFO (z pominięciem na platformach bez FIFO).
- Testy nowego bloku wymagają osobnego pełnego CI na nowym SHA. Nie zwiększać milestone przed PASS.
- Nie wykonano lokalnego pytest; weryfikacja odbywa się przez GitHub Actions. Nie zmieniano master, nie scalano, nie wdrażano, nie aktywowano płatnych usług, nie wykonywano płatności i nie kontaktowano klientów.


## 2026-12-25 — Naprawa kolizji ścieżek assets i odbiór CI
- Audyt branchy: `master` = `ec2cf7d`; `work/pc-first-no-model` = `4f3fcc0`; pozostałe branche zawierają odrębne, rozbieżne prace i nie zostały scalone.
- CI dla `4f3fcc0` ujawniło jeden wspólny błąd testu na Windows/macOS: automatyczne zbieranie assets nie odrzucało dwóch ścieżek różniących się wyłącznie wielkością liter. Test pomija przypadek, gdy sam system plików traktuje obie nazwy jako ten sam plik.
- Dodano jawne wykrywanie kolizji case-insensitive w automatycznym pakowaniu ZIP v2 oraz w bezpiecznym listowaniu assets. Weryfikacja nowego commita oczekuje na CI; nie oznaczać jako zaliczone przed PASS.
- Równoległe AI-agenty nie są dostępne w bieżącym środowisku; wykonano równoległe odczyty/porównania GitHub, bez udawania uruchomienia niezależnych agentów.
- Następny krok: pełne CI dla nowego SHA, następnie dalszy audyt Product Factory i pozostałych workstreamów. Nie scalano do master ani innych branchy.


## 2026-12-25 — Odbiór kolizji assets i równoległa orkiestracja

- Poprawka assets: commit `45e50280800bd2f3546a4620983031c87f37f500`; Astra tests run `51846319422` PASS (Linux/Windows, Python 3.12/3.13, cloud integration i package smoke tests), macOS run `51846319396` PASS (Python 3.12/3.13), Windows installer run `51846319388` PASS (verify/build/smoke test). Artefakt instalatora: `AstraAI-Windows-Setup-45e50280800bd2f3546a4620983031c87f37f500`, 20,321,141 bajtów, SHA-256 `75f509c786c80d6c0381707bc78473a298295871146ec4e192d6797e94cb68f8`.
- Utworzono izolowany branch `feature/parallel-agent-orchestration` od zweryfikowanego SHA `45e5028`.
- Dodano `AgentManager.run_parallel`, `AgentOrchestrator.run_parallel` i CLI `/orchestrate-parallel`. Równolegle działają maksymalnie trzy niezależne role specjalistyczne; nie dostają narzędzi workspace. `general` i `planner` są odrzucani w trybie równoległym. AI Gateway pozostaje wyłączony domyślnie.
- Dodano testy bariery współbieżności, preflight wszystkich ról, odrzucania współdzielonych agentów, odzyskiwania blokady po błędzie, sanitizacji błędów i zachowania trybu sekwencyjnego.
- Kod znajduje się na `feature/parallel-agent-orchestration` (commit `af4779256291c8d0443b92904382194ab0b92c14`). Ten branch nie uruchamia obecnych workflow, ponieważ filtry GitHub Actions obejmują wyłącznie `work/pc-first-no-model`; integracja do tego brancha i pełne CI są wymagane przed uznaniem funkcji za zweryfikowaną.


## Aktualny snapshot projektu — 2026-12-25

- Aktywny branch: `work/pc-first-no-model`; feature branch zachowany: `feature/parallel-agent-orchestration`.
- Aktualny HEAD: `6f9691564fa279e62128797d29fb5e58133e87a8`.
- Ostatni pełny zielony baseline: `45e50280800bd2f3546a4620983031c87f37f500` — trzy workflow PASS. Kolejny SHA ma uruchomione/oczekujące workflow po wykryciu i poprawieniu starego testu, który wymagał współdzielenia narzędzi przez specjalistę.
- Moduły według `core/module_catalog.py`: 14 łącznie, 1 lokalnie gotowy, 12 częściowych, 1 wyłączony, 0 planowanych. Wskaźnik gotowości modułów: 7,1% (wyłącznie `ready_local`).
- Zaimplementowano ograniczoną równoległą orkiestrację do trzech niezależnych specjalistów. Specjaliści nie mają narzędzi workspace, a testy wymuszają rzeczywistą współbieżność barierą synchronizacyjną. Wynik końcowy oczekuje na CI.
- Master nie został zmieniony. PR #3 pozostaje draftem; branch jest potomkiem master, ale nie jest scalany przed finalnym odbiorem.
- Cloud nie jest wdrożony, płatności live nie są aktywne, AI Gateway jest domyślnie wyłączony, publiczna rejestracja pozostaje wyłączona.
- Publiczne przyjmowanie danych klientów: NOT READY. Pełne bramki znajdują się w `docs/LAUNCH_READINESS.md`.
- Najbliższe kroki: odebrać CI dla `6f9691`; naprawić ewentualne błędy; następnie kontynuować E2E Product Factory, demo i odbiór desktopu, audyt security/cloud oraz pierwszy klientowy workflow bez kontaktowania klienta ani aktywacji usług bez zgody.


## 2026-12-25 — Równolegli specjaliści, bezpieczeństwo i polski demo-site

- Główna linia Astra: `work/pc-first-no-model`; kod przed checkpointem dokumentacyjnym: `8d429f4b5f44d9dbeb4b322632877fdd5ba30d30`.
- Feature branch `feature/parallel-agent-orchestration` został fast-forwardowany do tej samej linii. Nie jest osobnym projektem.
- Dodano siedem specjalistycznych ról z opisami zgodnymi z implementacją. Równoległa orkiestracja uruchamia maksymalnie trzy niezależne instancje bez narzędzi workspace. Weryfikacja wymaga dokładnego typu `ToolExecutor` i `ToolRegistry` oraz pustego rejestru; odrzucone są niestandardowe executory mogące nadpisać dispatch.
- Testy obejmują rzeczywistą współbieżność (bariera), preflight, kolejność wyników, sanitizację błędów, odzyskanie blokady oraz próbę wymuszenia `write_file` przez model specjalisty.
- Dodano polskojęzyczny demo-site `web/demo-firma-pl.html`, przełącznik języka w wersji angielskiej, link do wersji polskiej w portfolio i testy bezpieczeństwa/struktury obu wersji. To nadal fikcyjna koncepcja, nie realizacja klienta.
- Pozostałe branche `feature/agent-zero-integration`, `feature/autonomous-work-engine`, `feature/opencode-native-ui`, `work/full-agent-rebuild` oraz `main` należą do innych projektów i nie są scalane do Astry. Otwarte PR #1 i #2 nie są częścią tego zakresu. Brak dostępnej operacji usunięcia branchy w aktualnym GitHub connectorze; nie nadpisano ich.
- Utworzono kopię punktu master: `backup/master-before-astra-integration-2026-12-25` z SHA `ec2cf7d98a5e9bde16d9bad636164d40adc25f2a`.
- `master` jest przodkiem linii Astra, więc integracja może być fast-forward. PR #3 pozostaje draftem do czasu pełnego CI na dokładnym finalnym SHA.
- CI dla poprzedniego w pełni zweryfikowanego SHA `6f9691564fa279e62128797d29fb5e58133e87a8`: Astra tests, macOS compatibility i Windows installer PASS. Kolejne zmiany wymagają nowego odbioru.
- Klientowa gotowość pozostaje ograniczona: cloud nie jest wdrożony, płatności live wyłączone, publiczny intake NOT READY, brak potwierdzonego klienta i przychodu.


## 2026-12-25 — CI integracji master i ograniczenie uprawnień workflow

- Ostatni pełny kodowy checkpoint przed tą aktualizacją dokumentacji: `33d6dc9d6281ab82ed3273360aed3ccef156d151`.
- Usunięto `.github/workflows/apply-astra-city-patch.yml`: workflow miał uprawnienie `contents: write` i automatycznie commitował archiwum dostarczone przez pliki patch. Nie ma już potrzeby używania tego mechanizmu; zmiany są wykonywane bezpośrednio przez kontrolowane operacje Git.
- W workflow release uprawnienie `contents: write` ograniczono do joba publikującego; joby weryfikujące mają tylko read, a checkout nie zachowuje poświadczeń.
- Testy, macOS i Windows installer reagują teraz na push do `work/pc-first-no-model` i `master`; dodano również pull_request do `master`. Filtry ścieżek Windows pozostały ograniczone do kodu, testów i konfiguracji instalatora.
- Odbiór bieżącego kodu: Astra tests na macOS Python 3.12/3.13 PASS dla SHA `b503249661ae7dd4b9261ee0114a947cbc50e80d`; macierz Astra dla SHA `d7eca9302c54e8e22ada3212af4c813d8ad8f17c` ma Linux 3.12/3.13 i PostgreSQL PASS, Windows testy w toku; Windows installer build dla SHA `8d429f4b5f44d9dbeb4b322632877fdd5ba30d30` w toku.
- Najnowszy checkpoint po konfiguracji CI i release: `33d6dc9d6281ab82ed3273360aed3ccef156d151`; pełne CI dla tego SHA oczekuje na kolejkę GitHub Actions.
- Master nadal niezmieniony; przed integracją istnieje kopia `backup/master-before-astra-integration-2026-12-25`.


## 2026-12-25 — Integracja Astra City z master i odbiór końcowego branch CI

- PR #3 został scalony do `master` merge commit `dbb30c79fd88c3283d94029431e3cf2932d091b3`; jego head przed scaleniem: `e92118515efca8a8dbf4288620c43640e8723627`.
- Kopia poprzedniego master pozostaje zachowana na `backup/master-before-astra-integration-2026-12-25` (SHA `ec2cf7d98a5e9bde16d9bad636164d40adc25f2a`).
- Dla dokładnego head PR zakończyły się sukcesem: Astra tests run `51850345756` (Ubuntu/Windows Python 3.12/3.13, cloud integration, demo-product package), macOS compatibility run `51850345764` (Python 3.12/3.13), Windows installer run `51850345856` (verify, build, smoke-test instalacji/deinstalacji).
- Artefakt demo `astra-demo-product`: 1 725 bajtów, SHA-256 `ade9ee3928ba77af12135454f345916edd810a9cad20c61d282eac02c0f55df1`.
- Artefakt instalatora `AstraAI-Windows-Setup-b3881f277ac4caae58a742da8733ac6865735b4e`: 20 323 377 bajtów, SHA-256 `38b96e6c2107a825ba586198f1660eb725618dff8b72b71d5f6dbb81ffc84322`.
- Poprawiono dwa rozbieżne oczekiwania testów manifestu v2 i utwardzono zapis demo ZIP przed wyścigiem nadpisania pliku; CI dokładnego head jest zielone.
- Post-merge CI dla merge commit `dbb30c79` nie pojawiło się jeszcze w historii Actions w chwili tego wpisu. Nie deklarować master jako zweryfikowanego końcowego SHA, dopóki workflow na master nie zakończą się sukcesem.
- Pozostałe branche: `feature/agent-zero-integration`, `feature/autonomous-work-engine`, `feature/opencode-native-ui`, `work/full-agent-rebuild` i `main` zawierają niezależne projekty/prace i zostały pozostawione bez zmian. Nie zostały włączone do Astra City.
- Aktualne ograniczenia: generator tworzy statyczny landing page, nie dowolne aplikacje full-stack/sklepy; cloud nie jest wdrożony; publiczna gotowość danych klientów pozostaje NOT READY; płatności i kontakt z klientami nie są aktywowane; nie ma potwierdzonego klienta ani przychodu.
- Następny krok: odbiór CI na master, następnie dalszy rozwój generatora pełnych stron, E2E przeglądarki/desktopu, adversarial security, backup/restore rehearsal oraz klientowego procesu od briefu do dostawy.


## 2026-12-25 — Automatyczny odbiór lokalnych odnośników demo
- Zweryfikowany branch: `work/pc-first-no-model`; wejściowy HEAD: `122d292fbdfa88d6214a572efd62899aeeabcf58`.
- Dla wejściowego HEAD trzy wymagane workflow zakończyły się sukcesem: Astra tests `51852452169`, macOS compatibility `51852452166`, Windows installer `51852452178`.
- Dodano test integracyjny sprawdzający lokalne cele plików i kotwic w demo PL/EN oraz portfolio; test wymaga, aby rozstrzygnięte ścieżki pozostały wewnątrz katalogu `web/`.
- Zaktualizowano opis architektury, katalog modułów, roadmapę i changelog. Nie zmieniono statusów modułów ani licznika milestone.
- Testy nowego commita nie są jeszcze zaliczone; wymagane są trzy workflow dla końcowego SHA. Nie wykonano lokalnego pytest w tym środowisku.
- Następny krok: sprawdzić pełne CI dla nowego SHA. Po PASS rozpocząć kolejny blok security: adversarialne przypadki linków i ścieżek generatora oraz bezpieczne granice lokalnego intake.
- Nie wykonano merge, deploy, płatności, aktywacji modeli/usług zewnętrznych ani kontaktu z klientami.


- Uwaga operacyjna: commit `177d50129ab4e54d4064fe66d293ced7b7889a24` został utworzony przez Git Data API; bezpośrednio po aktualizacji ref GitHub nie zwrócił runów Actions dla tego SHA. Utworzono dodatkowy commit przez Contents API, aby wygenerować standardowe zdarzenie push i uruchomić wymagane workflow. SHA testowy pozostaje osobnym, audytowalnym rodzicem tego checkpointu.


## 2026-12-25 — Audyt wznowienia Astra City i lokalna weryfikacja

- Zweryfikowany HEAD gałęzi `work/pc-first-no-model`: `3ad757037aeb958355b2df41a5f4873eef3fffef`. Pull request #4 pozostaje otwarty i niescalony. Nie wykonano merge, nie zmieniano master, nie wdrażano usług ani nie aktywowano płatności/modeli.
- Źródła pobrano z artefaktu audytowego GitHub Actions przypisanego do dokładnego SHA `3ad757037aeb958355b2df41a5f4873eef3fffef`; lokalna kopia nie zawierała sekretów ani historii Git.
- Lokalny pełny zestaw: `python -m pytest -q -rs` — **963 passed, 9 skipped, 0 failed** (10,40 s). Wszystkie 9 pominiętych testów dotyczą PostgreSQL i braku lokalnego `DATABASE_URL`; osobny job `cloud-integration` dla tego samego SHA przeszedł na PostgreSQL 16.
- Dodatkowo PASS: `compileall` dla wszystkich pakietów Python, `node --check apps/web/app.js`, `node --check web/panel.js`, `bash -n` dla instalacji/deinstalacji i skryptów backup/restore.
- Reprodukowalny demo Product Factory zbudowano lokalnie przez `scripts/build_demo_product.py`; weryfikator zwrócił `verified=true`, ZIP zawiera `index.html` i `manifest.json`, CRC ZIP PASS. Lokalny artefakt testowy: 1 646 B, SHA-256 `38860f02d82373930427f639ade7f7ac2db26fa0da74940f7b1ecf0be30bc32c` (plik tymczasowy poza repozytorium).
- GitHub Actions dla dokładnego SHA `3ad757037aeb958355b2df41a5f4873eef3fffef`: Astra tests run `51853652109` PASS (Linux/Windows, Python 3.12/3.13, PostgreSQL integration, demo package, source bundle), macOS compatibility run `51853652119` PASS (Python 3.12/3.13), Windows installer run `51853652104` PASS (verify/build).
- Lokalny `pip-audit` nie był dostępny, a środowisko nie ma dostępu do PyPI; nie instalowano go. Workflow Astra tests wykonał własny `pip-audit` i zakończył się sukcesem.
- Inwentaryzacja kodu: 338 plików w tree, 83 pliki testowe, 77 pustych plików łącznie (w tym część `__init__.py` i historycznych/szkieletowych modułów). Puste moduły wymagają osobnego sprawdzenia referencji przed usunięciem lub implementacją; sama pustka nie dowodzi błędu runtime.
- Katalog `core/module_catalog.py`: 14 obszarów, 1 `ready_local`, 12 `partial`, 1 `disabled`; wskaźnik pełnej gotowości modułów 7,1% nie jest procentem realizacji wszystkich wymagań projektu.
- Nadal otwarte bramki produktu: pełny generator aplikacji/sklepów, przeglądarkowe i desktopowe E2E/manualny odbiór, test na docelowym PC, adversarial security, pełna próba odtworzenia backupu, trwałe workflow/zgody, cloud/monitoring i prawna gotowość do danych klientów. Publiczne dane klientów pozostają NOT READY; płatności, outreach i live AI pozostają wyłączone.
- Blokada w tej sesji: nie mam dostępu do fizycznego komputera użytkownika ani danych prawnych/organizacyjnych, a nieautoryzowane wdrożenie, uruchomienie płatności, kontakt z klientami lub wysłanie danych poza uzgodnioną infrastrukturę jest zabronione. Pozostałe prace lokalne mogą być kontynuowane bez tych działań.
- Nie podniesiono procentu ukończenia projektu i nie zadeklarowano 100%. Następny techniczny priorytet: adversarialne testy generatora/intake i pełny przegląd bezpieczeństwa, następnie E2E/restore i dalsze domykanie Product Factory.


## 2026-12-25 — Utwardzenie przenośności paczek Product Factory

- W `business/delivery_manifest.py` odrzucono nazwy urządzeń zastrzeżone przez Windows (CON, PRN, AUX, NUL, COM1–COM9, LPT1–LPT9 oraz warianty z cyframi superskryptowymi), również gdy nazwa ma rozszerzenie lub występuje w katalogu zagnieżdżonym. Zapobiega to tworzeniu ZIP-ów, których zawartości nie da się bezpiecznie rozpakować na Windows.
- Dodano 16 przypadków regresyjnych: 12 nazw niedozwolonych oraz 4 poprawne nazwy zawierające podobne fragmenty.
- Lokalna weryfikacja po zmianie: `python -m pytest -q -rs` — **979 passed, 9 skipped, 0 failed** (12,92 s). Pominięte testy wymagają lokalnego PostgreSQL; osobny job CI dla PostgreSQL pozostaje źródłem weryfikacji integracyjnej.
- PASS: `compileall`, `node --check apps/web/app.js`, `node --check web/panel.js`, `bash -n` dla instalacji, backupu i restore.
- Commity kodu i testów: `51546f2b7e0c8124ae830983979df0ac1f890e17`, `c4574316c538e34d81f6df4baf591dbf956f555c`. Pełne CI dla najnowszego commita musi zakończyć się sukcesem przed uznaniem poprawki za odebraną.
- Nie wykonano merge, nie zmieniono master, nie uruchomiono wdrożenia ani usług płatnych. Projekt pozostaje nieukończony; pozostałe bramki bezpieczeństwa i produktu nadal obowiązują.


## 2026-12-25 — Korekta regexu kontroli CSS

- Audyt zmian Product Factory wykrył podwójne escapowanie `\\s` w dwóch regexach kontroli właściwości CSS `behavior`; przez to wzorzec nie wykrywał separatorów whitespace tak, jak zakładano.
- Poprawiono oba wzorce w `business/quality.py` do pojedynczego escapowania regexu. Test regresyjny istniejący w `tests/test_quality.py` obejmuje odrzucanie `behavior:none` oraz `-moz-binding:none`.
- Commit poprawki: `3798d23e6912add22f2aa2dc61d021f3df7f9e83`. Pełne CI dla tego SHA jest wymagane; wyników nie przypisuje się wcześniejszemu SHA.
- Nie podniesiono procentu ukończenia; nie wykonano merge, deploy ani operacji płatnych.


## 2026-12-25 — Odporność kontroli CSS na komentarze

- Kontrola statycznego HTML normalizuje teraz komentarze CSS przed wyszukiwaniem aktywnych konstrukcji, aby odrzucać tokeny rozdzielone komentarzem (np. `u/**/rl(`, `@/**/import`, `behav/**/ior`). Niekompletne komentarze i backslash powodują odmowę.
- Dodano testy regresyjne dla atrybutu `style` i elementu `style`, w tym zaciemnionych tokenów URL, importu i właściwości legacy.
- Zmiany kodu/testów: `d100e7c1fff8d5b4e516c7f725d84a32cb8a1351`, `025c9742153bd53adc29e2c01d9f9e8bf1fd405d`. Pełne CI dla końcowego SHA pozostaje wymagane.


## 2026-12-25 — Wzmocnienie walidacji archiwów kopii zapasowych

- Audyt wykazał, że walidacja ZIP odtwarzanego backupu opierała się częściowo na znormalizowanych segmentach `pathlib`, przez co nie odrzucała jawnie wszystkich nieprzenośnych nazw Windows (nazwy urządzeń, ADS/strumienie NTFS, segmenty z końcową kropką/spacją, surowe puste i kropkowe segmenty).
- `storage/backup.py`: wspólna walidacja nazw archiwum sprawdza teraz surowe segmenty, znaki sterujące, limity długości, nazwy urządzeń Windows (w tym COM/LPT z superskryptami oraz CONIN$/CONOUT$), ADS i końcowe kropki/spacje. Odtwarzanie wykrywa kolizje ścieżek bez względu na wielkość liter i kanoniczną postać Unicode.
- `tests/test_backup.py`: dodano przypadki złośliwych nazw archiwum, zachowanie istniejącego katalogu przy odrzuceniu oraz kolizje wielkości liter; dodano też kontrolę nazw plików źródłowych na POSIX.
- Lokalne testy modułu backup po zmianie: **49 passed**. Pełny zestaw i CI dla nowego SHA wymagają ponownego potwierdzenia.
- Commity kodu/testów: `dbb361a1be4ba925b39ba1a3394f13d026a31570`, `6a8009f7c89c195c8f221bbe50c77a815ed8a8fd`. Brak merge/deploy, master bez zmian.


### Weryfikacja lokalna po hardeningu backup ZIP — 2026-12-25
- Pełny zestaw z najnowszym kodem: **1009 passed, 9 skipped, 0 failed** (10,15 s). Wszystkie pominięcia wymagają lokalnego `DATABASE_URL`; integracja PostgreSQL była wcześniej potwierdzona w CI dla poprzedniego, niezmienionego kodu backendu.
- Testy backup/restore: **49 passed**; pokrycie `storage/backup.py`: **87%**.
- `compileall`, `node --check` dla `apps/web/app.js` i `web/panel.js`, `bash -n` dla czterech skryptów instalacji/backup/restore: PASS.
- Fuzz sanity check 25 000 losowych nazw archiwum: bez wyjątków; przykładowe poprawne ścieżki POSIX/Unicode akceptowane.
- CI dla aktualnego SHA `2a73a1396cac6f158e5648398ba130a63d8fb291` jest w stanie `pending`; nie przypisujemy mu jeszcze wyniku PASS.


## 2026-12-25 — Dodatkowe utwardzenie nazw Unicode w backup ZIP
- Audyt walidatora _safe_archive_name wykazał, że nazwa zawierająca nieparzysty surogat Unicode mogła wywołać UnicodeEncodeError podczas pomiaru długości UTF-8 zamiast zostać odrzucona jako niebezpieczna.
- Zmieniono walidację na fail-closed: błąd kodowania zwraca False. Dodano regresje dla nieparzystego surogatu oraz kolizji NFC/NFD (np. złożony i rozłożony zapis tej samej nazwy).
- Commity: 7bcaddc2bc4558b4bd9de11f0cf561bb4598da2d (kod), 58aaec0344d9005d9a39f3b15cdd11cd66b78874 (testy).
- Testy lokalne nie zostały uruchomione w tej sesji; nowe testy i poprawka oczekują na pełne CI dla końcowego SHA. Nie oznaczać poprawki jako VERIFIED przed PASS.
- Nie zmieniano master, nie wykonywano merge/deploy ani operacji płatnych. Następny krok: odebrać CI na końcowym SHA, a następnie kontynuować adversarialny audyt Product Factory i backup/restore.


## 2026-12-25 — Spójność nazw źródłowych w backup ZIP
- Audyt wykazał niespójność: restore odrzucał kolizje ścieżek po NFC + casefold, ale create_directory_backup mógł wcześniej utworzyć archiwum zawierające takie kolizje na systemie plików rozróżniającym nazwy.
- Dodano identyczną walidację unikalności znormalizowanych ścieżek podczas tworzenia kopii. Konflikt jest wykrywany przed publikacją ZIP, a plik tymczasowy nie zostaje opublikowany.
- Dodano regresje dla nazw różniących się wielkością liter oraz równoważnych nazw NFC/NFD; testy pomijają systemy plików, które same scalają te nazwy.
- Zmiana oczekuje na pełne CI dla nowego SHA. Nie zwiększać postępu kryteriów przed PASS.
- Ostatni zweryfikowany baseline przed zmianą: 31585e68720097cfaf47a73cd3617baf081e2c49; Astra tests, macOS compatibility i Windows installer — PASS dla dokładnego SHA.


## 2026-12-25 — Product Factory: kolizje ścieżek Unicode
- Audyt ZIP v2 wykazał, że manifest i verifier wykrywały kolizje case-insensitive, ale nie kolizje równoważnych nazw Unicode NFC/NFD. Takie wpisy mogą nadpisywać się na systemach plików normalizujących Unicode.
- Dodano normalizację pełnych ścieżek do NFC + casefold zarówno przy budowie manifestu, jak i weryfikacji ZIP. Nieprawidłowe sekwencje Unicode są odrzucane jako błąd walidacji.
- Dodano testy regresyjne dla kolizji NFC/NFD i lone surrogate.
- Zmiana oczekuje na CI dla własnego SHA; nie przypisuje się jej wyników wcześniejszych workflow.


## 2026-12-25 — Cloud auth rate-limit hardening
- Audyt wykazał, że limiter logowania usuwał najstarszy aktywny bucket po osiągnięciu 4096 kluczy. Atakujący mógł generować nowe identyfikatory kont i wypierać istniejące liczniki.
- Zastąpiono własną mapę wspólnym `SlidingWindowRateLimiter` z twardym limitem kluczy; po wyczerpaniu pojemności nowe tożsamości są odrzucane, a aktywne liczniki nie są usuwane.
- Dodano test regresyjny wyczerpania pojemności. Limiter nadal jest lokalny dla procesu i nie zastępuje limitowania na zaufanej krawędzi dla wdrożenia wieloinstancyjnego.
- Poprawka oczekuje na pełne CI dla nowego SHA.


## 2026-12-26 — Cloud auth: niezależne limity konta i źródłowego IP
- Dalszy audyt wykazał, że limiter oparty na kluczu złożonym (IP + e-mail) można było omijać przez rotowanie jednego z wymiarów.
- `CloudApp` stosuje teraz dwa niezależne sliding-window limity: 10 prób/15 min na znormalizowane konto oraz 30 prób/15 min na źródłowy adres IP. Oba mają twardy limit 4096 kluczy; przy pełnej pojemności nowe klucze są odrzucane zamiast wypierać aktywne liczniki.
- Dodano regresje dla rotowania e-maili z jednego IP i rotowania IP dla jednego konta. Limity są procesowe; dla wielu instancji nadal wymagany jest zaufany, współdzielony limiter brzegowy.
- Kod/testy: commit `e673149bb795cc302283fcb3d18892b0b5b9f7b9`. Pełne CI tego SHA jest oczekujące; nie oznaczać jako VERIFIED do zakończenia testów Linux/Windows/macOS, PostgreSQL, smoke pakietów i audytu zależności.


## 2026-12-26 — Cloud auth: ochrona pojemności limitera kont przed zablokowanym IP
- Dodatkowy przegląd wykazał, że po przekroczeniu limitu IP kolejne żądania nadal tworzyły wpisy w limiterze kont. Rotowanie e-maili z jednego zablokowanego adresu mogło wyczerpać globalną pojemność 4096 kluczy kont.
- Zmieniono kolejność: najpierw sprawdzany jest limit źródłowego IP; po jego przekroczeniu żądanie kończy się bez alokowania/zużywania klucza konta.
- Dodano regresję: zablokowany adres nie może zająć ostatniego wolnego klucza konta i uniemożliwić logowania z innego IP.
- Test lokalny i pełne CI dla nowego SHA wymagane; nie oznaczać poprawki jako VERIFIED przed PASS.


## 2026-12-26 — Odbiór cloud auth limiter na końcowym SHA

- Końcowy commit kodu: `adbced3447624526512aa5526d3e0b59b3dd090c`, branch `work/pc-first-no-model`.
- Poprawka kolejności limitów IP/konto i regresja ochrony pojemności kont przeszły pełny lokalny zestaw z dokładnego źródła artefaktu tego SHA: **1020 passed, 9 skipped, 0 failed**. Pominięte testy wymagają lokalnego `DATABASE_URL`.
- Dodatkowo: cloud/security subset **60 passed**; `compileall`, składnia JS i Bash — PASS; test współbieżności 200 prób potwierdził dokładnie 10 dopuszczonych żądań dla konta; pomiar limitera przy 4096 kluczach utrzymał limit pamięci (około 6,09 MiB dla jednego limitera z 30 zdarzeniami na klucz).
- Pełne GitHub Actions dla dokładnego SHA: Astra tests run `51862856763` — PASS (Linux/Windows, Python 3.12/3.13, PostgreSQL/cloud integration, demo package); macOS compatibility run `51862856755` — PASS (Python 3.12/3.13); Windows installer run `51862856754` — PASS (verify, build, install/run/uninstall smoke test i kontrola danych użytkownika).
- Zmiana zabezpiecza przed wyczerpaniem mapy kluczy kont przez żądania z adresu IP, który już przekroczył limit. Limity nadal są procesowe; publiczne multi-instance wymaga zaufanego współdzielonego limitera brzegowego.
- Weryfikacja obejmuje wyłącznie ten SHA. Nie oznacza gotowości całego Astra City ani gotowości produkcyjnej cloud.


## 2026-12-26 — Product Factory: blokada zewnętrznych żądań przez atrybuty HTML

- Audyt statycznego HTML wykrył pominięte atrybuty URL: `background` może pobierać zewnętrzny obraz, a `ping` i `attributionsrc` mogą uruchamiać żądania raportujące po kliknięciu linku.
- Rozszerzono listę atrybutów URL odrzucanych przez QA; wyjątkiem pozostaje wyłącznie jawna nawigacja przez bezpieczny `a href` (HTTPS lub lokalny anchor).
- Dodano regresję dla zewnętrznego background image, ping endpoint i attribution endpoint. Testy i CI dla nowego SHA wymagane przed uznaniem poprawki za VERIFIED.


## 2026-12-26 — Product Factory: rozszerzenie kontroli atrybutów URL

- Commit kodu/testów: `707832c8c8a44a40709f0f9736f87826e3d8f6c4`.
- QA statycznego HTML odrzuca teraz także atrybuty `background`, `ping` i `attributionsrc`, ograniczając zewnętrzne pobieranie zasobów i raportowanie po kliknięciu linków.
- Testy lokalne z drzewa źródłowego opartego na zweryfikowanym SHA poprzedzającym tę zmianę: `tests/test_quality.py` **17 passed**; pełny zestaw **1021 passed, 9 skipped, 0 failed**; compileall, JS i Bash syntax — PASS.
- Fikcyjna paczka Product Factory została zbudowana ponownie; builder zwrócił `verified: true`.
- GitHub Actions dla dokładnego SHA `707832c` utworzyło workflow push i pull_request, ale wszystkie pozostają `pending` bez utworzonych jobów. Nie oznaczać poprawki jako VERIFIED do pełnego CI.


## 2026-12-26 — Odbiór hardeningu statycznego HTML Product Factory

- Commit kodu/testów: `707832c8c8a44a40709f0f9736f87826e3d8f6c4`; końcowy checkpoint CI z identycznym drzewem kodu: `3a5412b57a187b93765b0d4bf6a07ee464fa8b37`.
- QA statycznego HTML blokuje URL-bearing atrybuty `background`, `ping` i `attributionsrc`. Dopuszczona nawigacja pozostaje ograniczona do walidowanego HTTPS `a href` i lokalnego fragmentu.
- Pełny lokalny zestaw z artefaktu źródłowego końcowego checkpointu: **1021 passed, 9 skipped, 0 failed**. `tests/test_quality.py`: 17 passed. Pominięte testy wymagają lokalnego PostgreSQL `DATABASE_URL`; integracja PostgreSQL w CI PASS.
- PASS: `compileall`, składnia JavaScript i Bash, test case-insensitive dla atrybutów HTML oraz budowa demo ZIP (`verified: true`).
- Pełne CI dla identycznego drzewa kodu:
  - Astra tests push `51863636933` — PASS; PR `51863643957` — PASS (Linux/Windows, Python 3.12/3.13, PostgreSQL/cloud, demo package).
  - macOS compatibility push `51863636958` — PASS; PR `51863643966` — PASS (Python 3.12/3.13, package smoke, pip-audit).
  - Windows installer PR `51863643983` — PASS (verify, build, install/run/uninstall smoke test, kontrola zachowania danych użytkownika).
- Wcześniejsze runy dla commita `707832c` zostały anulowane przed przydzieleniem jobów po przesunięciu branch. Weryfikację powtórzono na checkpointcie `3a5412b5` z identycznym drzewem; wszystkie wymagane workflow zakończyły się sukcesem.
- Nie zmieniano `master`, nie wykonywano merge ani deploymentu. Ten odbiór dotyczy tylko hardeningu statycznego HTML i nie oznacza ukończenia całego Astra City.


## 2026-12-26 — Backup/restore: blokada FIFO i limit wejściowego ZIP

- Audyt wykazał, że `restore_directory_backup` przekazywał ścieżkę bezpośrednio do `zipfile.ZipFile`; wskazanie FIFO mogło zablokować proces na otwieraniu pliku.
- Przywracanie sprawdza teraz zwykły typ pliku przed otwarciem, otwiera deskryptor z `O_NONBLOCK` i `O_NOFOLLOW` (gdy dostępne), porównuje inode/dev z metadanymi przed otwarciem oraz kontroluje metadane po odczycie.
- Dodano limit rozmiaru wejściowego archiwum (domyślnie limit rozpakowanych danych + 64 MiB, maksymalnie 2 GiB) oraz opcję `max_archive_bytes`.
- Odrzucane jest także archiwum znajdujące się wewnątrz katalogu, który restore ma zastąpić, aby nie usunąć własnego pliku wejściowego podczas wymiany katalogów.
- Testy lokalne: moduł backup **56 passed**; pełny zestaw **1024 passed, 9 skipped, 0 failed**; compileall, JS i Bash syntax — PASS. Test FIFO działa w subprocess z timeoutem, więc regresja nie może zawiesić całego zestawu.
- Pełne CI dla nowego SHA wymagane przed uznaniem poprawki za VERIFIED.


## 2026-12-26 — Odbiór hardeningu backup/restore ZIP

- Commit kodu/testów: `f0493c08d2a06cc2718592a8270bc996ed414123`.
- Potwierdzony błąd przed poprawką: restore z FIFO blokował proces (odtworzone w subprocess z timeoutem 1 s).
- Poprawka: sprawdzenie typu pliku przed otwarciem; deskryptor `O_NONBLOCK` i `O_NOFOLLOW` tam, gdzie dostępne; kontrola dev/inode i metadanych po odczycie; limit skompresowanego ZIP niezależny od limitów rozpakowania; odrzucenie archiwum położonego wewnątrz katalogu zastępowanego przez restore.
- Limity: domyślny limit archiwum = `min(2 GiB, max_total_bytes + 64 MiB)`; parametr `max_archive_bytes` może być jawnie ustawiony w zakresie 1 B–2 GiB.
- Testy lokalne z dokładnego źródła artefaktu SHA: `tests/test_backup.py` **56 passed**; pełny zestaw **1024 passed, 9 skipped, 0 failed**; compileall, JS i Bash syntax — PASS; demo ZIP `verified: true`.
- GitHub Actions dla dokładnego SHA:
  - Astra tests push `51864754229` i PR `51864758795` — PASS (Linux/Windows, Python 3.12/3.13, cloud integration, demo package).
  - macOS push `51864754283` i PR `51864758784` — PASS (Python 3.12/3.13, package smoke, dependency audit).
  - Windows installer push `51864754157` i PR `51864758740` — PASS (verify, build, install/run/uninstall smoke, dane użytkownika).
- Gałąź `master` pozostaje bez zmian: `a166e1b5130a9b9b3ab26b212f270d657daab659`. Nie wykonano merge ani deploymentu.


## 2026-12-26 — Odbiór Order intake symlink guard i kontrola wymiarów obrazów

- Symlink guard w `OrderStore` — commit `f6c32372eedbd06adcf7480174c199f591d43f70`; lokalny pełny zestaw 1025 PASS, 9 SKIPPED; sześć workflowów push/PR (Astra tests, macOS, Windows installer) — PASS.
- Dalsze lokalne hardening: JPEG SOF i WebP VP8X/VP8/VP8L nagłówki są parsowane pod kątem wymiarów; wszystkie typy obrazów mają limit 10000 px na bok i 20 mln pikseli. Ogranicza to ryzyko przesłania małego pliku deklarującego ogromną bitmapę.
- Testy lokalne łącznie po zmianie image headers: Order intake **48 passed**; pełny zestaw **1033 passed, 9 skipped, 0 failed**; compileall, JS/Bash syntax i demo package — PASS.
- Zmiana parsera JPEG/WebP jest w tym commicie i wymaga pełnego CI przed VERIFIED. Walidacja wymiarów jest nagłówkowa; nie jest pełnym dekodowaniem ani walidacją CRC pliku.


## 2026-12-26 — Korekta regresji testów JPEG/WebP

- Artefakt źródłowy commita `ab9b2d4b78367dea8d2c4fdf2ce864c2d06077ff` wykazał 2 niezaliczone testy fixture JPEG/VP8L: sekwencje bajtów w testach zostały podwójnie escapowane podczas zapisu do GitHub.
- Wcześniejszy lokalny wynik 1033 PASS dotyczył ręcznie poprawionej kopii roboczej, a nie dokładnego artefaktu; nie jest traktowany jako dowód dla commita.
- Poprawiono fixture testowe do rzeczywistych bajtów binarnych. Nowy commit wymaga ponownego pełnego testu i CI przed VERIFIED.


## 2026-12-26 — Odbiór Order intake image dimension guard

- Commit kodu/testów: `fcb4508c474c188ef50ee5a96cf4298bfe3ab515`.
- Artefakt źródłowy pobrany dla dokładnego SHA: pełny zestaw **1033 passed, 9 skipped, 0 failed**; testy `test_order_intake.py` + `test_backup.py`: **104 passed**.
- Poprawione fixture testowe zawierają rzeczywiste bajty JPEG/WebP. Weryfikacja dokładnego artefaktu potwierdziła, że poprzedni problem podwójnego escapowania nie występuje.
- Kontrole dodatkowe: compileall, składnia JS i Bash — PASS; demo ZIP builder — `verified: true`.
- Limity obrazów: maksymalnie 10000 px na bok i 20 mln pikseli; parsowanie PNG IHDR, JPEG SOF oraz WebP VP8X/VP8/VP8L. Jest to kontrola wymiarów nagłówka, nie pełne dekodowanie obrazu.
- Pełne GitHub Actions dla dokładnego SHA:
  - Astra tests push `51866434776` i PR `51866439401` — PASS (Linux/Windows, Python 3.12/3.13, cloud integration, demo package).
  - macOS push `51866434781` i PR `51866439459` — PASS (Python 3.12/3.13, package smoke, dependency audit).
  - Windows installer push `51866434805` i PR `51866439508` — PASS (verify, build, install/run/uninstall smoke, dane użytkownika).
- Poprzedni artefakt `ab9b2d4` ujawnił 2 błędne fixture; poprawka testów została zapisana w `fcb4508c` i ponownie zweryfikowana na dokładnym artefakcie.


## 2026-12-26 — Wznowienie i audyt bieżącego HEAD

- Zweryfikowany branch: `work/pc-first-no-model`; HEAD wejściowy: `33b29f1a6ac4586abaf7d82f7e20f44ef7adc947`. `master` pozostaje na `a166e1b5130a9b9b3ab26b212f270d657daab659`; nie wykonano merge ani deploymentu.
- Audyt wykrył nieaktualny SHA w nagłówkowej sekcji bieżącego stanu `docs/ROADMAP.md` (wskazywała `fcb4508c` mimo nowszego dokumentacyjnego HEAD). Poprawiono wpis i doprecyzowano, że wynik 1033 PASS/9 SKIPPED dotyczy dokładnego artefaktu kodowego `fcb4508c`, nie zmian dokumentacyjnych.
- Dla dokładnego HEAD `33b29f1a6ac4586abaf7d82f7e20f44ef7adc947` wszystkie sześć workflowów push/PR zakończyło się sukcesem: Astra tests `51867089746` / `51867094889`; macOS `51867089755` / `51867094905`; Windows installer `51867089727` / `51867094884`.
- Przejrzano `tests/test_delivery_package.py`: obecne testy obejmują limity plików i bajtów, puste/zagnieżdżone assets, snapshot, symlinki, kolizje case-insensitive, pliki specjalne, integralność ZIP i scenariusz end-to-end CRM → produkt → QA → dostawa.
- Uaktualniono roadmapę: oznaczono jako potwierdzone tylko te pozycje, których testy są obecne i których pełne CI przeszło na dokładnym HEAD. Nie zmieniono statusów ręcznego odbioru, testów czystego środowiska, wdrożenia ani przeglądu prawnego.
- Ograniczenie: w tej sesji nie ma checkoutu repozytorium ani lokalnego test runnera; nie wykonano ponownie lokalnego pytest. Poprzedni wynik dokładnego artefaktu kodowego `fcb4508c` pozostaje osobno udokumentowany.


## 2026-12-26 — Lokalny test dokładnego artefaktu źródłowego

- Pobrano artefakt `astra-source-audit` (ID `17880396063`) z GitHub Actions run `51867089746`, którego `head_sha` to `33b29f1a6ac4586abaf7d82f7e20f44ef7adc947`.
- Rozpakowano źródłowy `astra-source.tar.gz` do tymczasowego katalogu poza repozytorium i uruchomiono pełny zestaw: **1033 passed, 9 skipped, 0 failed** (12,09 s).
- `python -m compileall -q .` — PASS; `bash -n` dla wszystkich skryptów `.sh` — PASS; `node --check` dla obu plików `.js` — PASS.
- To jest bezpośrednia lokalna weryfikacja źródła związanego z dokładnym SHA `33b29f1a`; nie przypisuje się jej nowemu dokumentacyjnemu commitowi. Bieżący branch tip przed tą aktualizacją dokumentacji: `77998bf01ec55e9885009a789e871e2c6eb53bd5`.
- Nadal wymagane: manualny odbiór UI na komputerze/telefonie, test odtworzenia na czystym środowisku oraz czynności wymagające konta/urządzenia użytkownika. Nie wykonano wdrożenia ani merge.


## 2026-12-26 — Product Factory: bounded asset tree traversal

- Zidentyfikowano lukę zasobową: limity plików i bajtów nie ograniczały liczby pustych katalogów ani głębokości drzewa `assets`; skanowanie mogło wykonać nieograniczoną pracę na drzewie złożonym z pustych katalogów.
- Dodano wspólny iterator dla tworzenia paczki i listowania assets: maksymalnie 512 katalogów (wliczając root), maksymalna głębokość 16, kontrola typów bez podążania za symlinkami, limit ścieżki 240 znaków.
- Dodano cztery regresje parametryzowane dla obu API: zbyt wiele katalogów i zbyt duża głębokość.
- Testy dokładnego źródła po zmianie: `tests/test_delivery_package.py` 44 passed; pełny zestaw **1037 passed, 9 skipped, 0 failed**; compileall, Bash i JavaScript syntax — PASS.
- Weryfikacja CI dla nowego SHA oczekuje. Nie wykonano testów na komputerze użytkownika; w tym środowisku nie jest dostępny bezpośredni kanał zdalnego pulpitu.


## 2026-12-26 — Product Factory ZIP adversarial regressions

- Dodano testy weryfikatora ZIP v2: wysoki współczynnik kompresji (2 MiB powtarzalnego payloadu), nieobsługiwana metoda BZIP2 oraz wpis symlink.
- Pierwsze uruchomienie ujawniło błędne oczekiwania regex w dwóch testach (komunikaty implementacji były poprawne); poprawiono asercje i ponowiono testy.
- Testy `test_delivery_zip.py` + `test_delivery_package.py`: **53 passed**. Pełny zestaw: **1040 passed, 9 skipped, 0 failed**; compileall, Bash i JavaScript syntax — PASS.
- CI dla commitów z ograniczeniami drzewa assets nadal w toku; testy ZIP będą uruchomione ponownie po commicie.


## 2026-12-26 — Automatyczny audyt driftu katalogu modułów

- Dodano `scripts/check_module_catalog.py`: waliduje obecność wszystkich kluczy modułów, zgodność statusów i liczebności w podsumowaniu `docs/MODULE_CATALOG.md` względem `core/module_catalog.py`.
- Dodano testy pozytywne i negatywne (zmiana statusu oraz liczby modułów). Zaktualizowano opis Product Factory o limity katalogów assets.
- Lokalny pełny zestaw na dokładnym źródle kodowym `9862fa5`: **1042 passed, 9 skipped, 0 failed**; kontrola skryptu `Module catalog OK`, compileall — PASS.
- Pełne CI dla najnowszego commita dokumentacyjno-testowego oczekuje.

- Dodatkowy test CLI potwierdza, że celowo rozjechany status modułu kończy się kodem 1 i wskazuje konkretny moduł; `tests/test_module_catalog.py` 12 passed.


## 2026-12-26 — Product Factory: limit wpisów katalogowych

- Dalszy przegląd ujawnił, że sortowanie `os.scandir` materializowało wszystkie wpisy w pojedynczym katalogu przed zastosowaniem limitów liczby plików/katalogów. Dodano twardy limit 640 wpisów łącznie, egzekwowany w trakcie iteracji przed sortowaniem.
- Limit współdziała z 512 katalogami, 128 plikami, 2 MiB na plik, 8 MiB łącznie i głębokością 16 poziomów.
- Dodano testy regresyjne dla listowania i tworzenia paczki przy 641 wpisach. Pełny zestaw lokalny: **1045 passed, 9 skipped, 0 failed**; skrypt katalogu modułów, compileall — PASS.
- CI dla nowego SHA oczekuje.


## 2026-12-26 — Weryfikacja kompletnego kodowego SHA 457013f

- Kodowy commit: `457013f8a67b5c04a0756e8369b771dec31f055e`; branch: `work/pc-first-no-model`. Branch `master` pozostał na `a166e1b5130a9b9b3ab26b212f270d657daab659`. PR #4 pozostaje otwarty; nie wykonano merge ani wdrożenia.
- Pobrano artefakt `astra-source-audit` z workflow `51947677139`, zawierający dokładne źródło tego SHA. Pełny zestaw: **1045 passed, 9 skipped, 0 failed**. Wszystkie pominięcia to testy `tests/test_cloud_postgres.py` wymagające lokalnego `DATABASE_URL`.
- Dla dokładnego SHA `457013f` wszystkie sześć workflowów push/PR zakończyło się sukcesem:
  - Astra tests push `51947677139` i PR `51947682029` — PASS (Linux/Windows, Python 3.12/3.13, cloud integration, source bundle, demo package).
  - macOS compatibility push `51947677172` i PR `51947682017` — PASS (Python 3.12/3.13).
  - Windows installer push `51947677155` i PR `51947682005` — PASS (verify, build, install/run/uninstall smoke, bezpieczeństwo danych użytkownika).
- PostgreSQL integration w CI (PostgreSQL 16) — PASS. Dependency audit — brak znanych podatności; `astra-ai` pominięto, ponieważ pakiet nie jest opublikowany w PyPI.
- Wygenerowany artefakt demo pobrano i sprawdzono: ZIP zewnętrzny bez błędu CRC; wewnętrzny ZIP v2 przechodzi `verify_delivery_zip` (`passed: true`, `file_count: 1`, `total_bytes: 2815`).
- Dodatkowe kontrole dokładnego źródła: `python scripts/check_module_catalog.py` — PASS; `compileall` — PASS; wszystkie skrypty Bash i pliki JavaScript — składnia PASS.
- Próba automatycznego odbioru UI w Chromium sandbox zakończyła się blokadą środowiska (`ERR_BLOCKED_BY_ADMINISTRATOR`) zarówno dla `127.0.0.1`, jak i `file://`. W bieżącym kanale nie jest udostępnione narzędzie zdalnego sterowania pulpitem użytkownika; fizyczny PC acceptance nie został wykonany mimo deklarowanego połączenia PC.
- Lokalny `pip check` wykazał konflikt globalnego środowiska sandbox (`moviepy` wymaga `pillow<12`, zainstalowano `pillow 12.3.0`); nie wynika on z deklarowanych zależności projektu w `pyproject.toml` i nie zastępuje zielonego CI dependency audit.
- Otwarte bramki: ręczny odbiór przeglądarkowy/PC, czyste środowisko restore, dalsze adversarial testy backup ZIP/path race, trwała orkiestracja, public cloud hardening i legal/customer acceptance. Nie oznaczać ich jako wykonanych.


## 2026-12-26 — Doprecyzowanie granicy bezpieczeństwa Product Factory

- Dokumentacja bezpieczeństwa doprecyzowuje teraz limit 640 wpisów katalogowych oraz rozróżnia odrzucanie obserwowanych symlinków od pełnej ochrony przed TOCTOU.
- Znane ryzyko: ścieżkowe przejście po katalogach nie eliminuje we wszystkich systemach wyścigu podmiany katalogu nadrzędnego pomiędzy skanowaniem a otwarciem. Końcowy plik ma no-follow i kontrolę inode/metadanych, ale descriptor-relative traversal dla POSIX i równoważny mechanizm Windows wymagają osobnego hardeningu i deterministycznych testów. Nie oznaczać tej ochrony jako zakończonej.


## 2026-12-26 — Product Factory POSIX descriptor-relative traversal

- Audyt wejściowy: `Shvvit/ai-agent`, branch `work/pc-first-no-model`, kodowy baseline `457013f8a67b5c04a0756e8369b771dec31f055e`; `master` nie był modyfikowany.
- Zastąpiono ścieżkowe przechodzenie po assets na wspieranych POSIX systemach przechodzeniem descriptor-relative. Przypinane są deskryptory workspace, `products`, katalogu produktu i `assets`; katalogi potomne są otwierane względem deskryptora rodzica z `O_NOFOLLOW` i kontrolą dev/inode. Pliki są otwierane i odczytywane względem przypiętego katalogu, a nie ponownie przez ścieżkę.
- Generator ZIP v2 i podgląd assets korzystają teraz z bajtów odczytanych w trakcie bezpiecznego przejścia, bez ponownego otwierania ścieżki.
- Dodano pięć deterministycznych regresji: zamiana katalogu na symlink po stat, zamiana pliku na symlink po stat oraz zamiana katalogu na inny katalog między stat i open oraz zamknięcie deskryptora po błędzie `fstat` oraz wymuszone testy ścieżki kompatybilności bez `dir_fd`.
- Testy dokładnego lokalnego drzewa po zmianie: pełny zestaw **1050 passed, 9 skipped, 0 failed**; `tests/test_delivery_package.py` **51 passed**. Pominięte testy wymagają lokalnego `DATABASE_URL`; PostgreSQL 16 jest objęty osobnym jobem CI baseline.
- Kontrole dodatkowe: `scripts/check_module_catalog.py` PASS (14 modułów); `compileall` PASS; wszystkie skrypty Bash `bash -n` PASS; wszystkie pliki JavaScript `node --check` PASS; demo ZIP v2 `verified: true`, CRC PASS.
- **Ograniczenie platformowe:** Windows nadal używa ścieżkowej ścieżki kompatybilności. Równoważna ochrona oparta na uchwytach i reparse-point oraz deterministyczne testy Windows pozostają otwarte. Nie deklarować pełnej ochrony TOCTOU cross-platform.
- Dokładny kodowy SHA `7574ddfb4ff2faf33d3b7bf56030fa1b224d5ce9` przeszedł pełne CI push i PR: Astra tests Linux/Windows Python 3.12/3.13 PASS; macOS Python 3.12/3.13 PASS; PostgreSQL/cloud integration PASS; Windows installer build, smoke test i kontrola bezpieczeństwa deinstalacji PASS; audyt zależności PASS; demo Product Factory build i ZIP verification PASS.
- Pobrany artefakt źródłowy dla SHA `7574ddf` i uruchomiony lokalnie: compileall PASS; **1050 passed, 9 skipped, 0 failed**. Pominięte testy wymagają lokalnego `DATABASE_URL`; osobny job PostgreSQL CI przeszedł.
- CI wygenerowało artefakt `astra-demo-product`; archiwum v2 zostało dodatkowo niezależnie zweryfikowane (`verified: true`, 1 plik `index.html`, 2815 bajtów).
- PR #4 pozostaje otwarty i niescalony. `master` nie był modyfikowany. Usługi Render `Astra` i `astra-cloud-1f34` mają `autoDeploy=no`; nie wykonano wdrożenia produkcyjnego.
- Nadal otwarte: równoważna ochrona Windows przed TOCTOU/reparse-point, ręczny odbiór na Twoim PC, restore/rollback drill, prawny i prywatnościowy przegląd oraz rzeczywista konfiguracja płatności. Cloud nie jest live-verified; nie ma potwierdzonego klienta ani przychodu.


## 2026-12-26 — Wznowienie, lokalny audyt źródła i status CI

- Repozytorium: `Shvvit/ai-agent`; branch: `work/pc-first-no-model`; aktualny HEAD wejściowy: `57f9832371f21bbc8ab9c3c7562297ef428c63dc`; PR #4 otwarty, niescalony. `master` pozostaje bez zmian.
- Pobrano artefakt `astra-source-audit` z workflow `52004599411`, zawierający dokładne źródło SHA `57f9832`. Lokalnie: `python -m compileall` PASS; **1050 passed, 9 skipped, 0 failed** (16,41 s). Pominięte testy wymagają lokalnego PostgreSQL; osobny cloud integration job PostgreSQL 16 w CI PASS.
- Dodatkowe kontrole lokalne: `scripts/check_module_catalog.py` PASS (14 modułów); wszystkie skrypty Bash `bash -n` PASS; `node --check` dla `apps/web/app.js` i `web/panel.js` PASS; `scripts/build_demo_product.py` wygenerował ZIP 1646 B, `verified: true`, SHA-256 `38860f02d82373930427f639ade7f7ac2db26fa0da74940f7b1ecf0be30bc32c`; CRC ZIP PASS.
- GitHub Actions dla push SHA `57f9832`: Astra tests wszystkie macierze Linux/Windows Python 3.12/3.13, PostgreSQL integration, source bundle i demo package — PASS; Windows installer verify/build/install/run/uninstall smoke — PASS. MacOS push workflow pozostawał pending w chwili zapisu. PR checks dla Astra tests, macOS compatibility i Windows installer — PASS.
- Dla kodowego SHA `7574ddf` pełne CI i lokalny zestaw 1050/9/0 zostały wcześniej potwierdzone. Zmiany po nim obejmowały dokumentację; nie przypisuje się wyników do innych SHA.
- Weryfikacja źródła nie obejmuje fizycznego PC użytkownika ani ręcznego odbioru UI. Nie wykonano restore/rollback drill, wdrożenia produkcyjnego ani testów live z dostawcą płatności.
- Znane blokady techniczne: Windows reparse-point/TOCTOU dla Product Factory; pełny generator aplikacji/sklepów; trwały rejestr delegacji agentów; pełne przeglądarkowe/desktop E2E; restore/rollback rehearsal; brak docelowego PayPal adaptera (kod zawiera legacy Stripe); brak live-verified Cloud.
- Nie wykonano zmian `master`, merge, deploy, operacji finansowych ani kontaktu z klientami.


## 2026-12-26 — Finalny checkpoint dokumentacyjny tej sesji

- Po audycie kodowym SHA `57f9832371f21bbc8ab9c3c7562297ef428c63dc` wykonano synchronizację `docs/ROADMAP.md`, `docs/MODULE_CATALOG.md`, `docs/PROJECT_TREASURY_PAYMENTS.md`, `PROJECT_STATE.md` i `CHANGELOG.md` na tej samej gałęzi roboczej.
- Commity synchronizacji: `4bebc50a11f7d67bb2d816382930ed71cef98e1a`, `a663642c41b9f8bd69ca34105a87e5f3ee9a96a8`, `f39c3ebb8ad66b25a84474571d94005962af7da1`, `a4d58a01c98b5d4021e9eddea48204543ac96e0c`, `5e306da5275e772969de09f804d926828e48da83`; changelog correction commit: `6dea0779e861e4376029e65337806154a6d3c4b7`.
- Ten wpis dokumentuje wynik źródła SHA `57f9832`, nie oznacza automatycznie, że nowy dokumentacyjny HEAD przeszedł CI. Pełne workflow muszą zakończyć się na końcowym SHA.
- `master` nietknięty; PR #4 nadal otwarty i niescalony; brak wdrożeń produkcyjnych.


## 2026-12-26 — PayPal decision documentation checkpoint

- Zastąpiono operacyjne instrukcje Stripe informacją, że Stripe jest legacy adapterem, a PayPal jest docelowym providerem. PayPal integration nie istnieje jeszcze w kodzie; nie wykonano połączeń API, konfiguracji danych dostępowych ani płatności.
- Dokumentacja wymaga teraz implementacji PayPal sandbox, OAuth, order/capture, oficjalnego webhook verification, idempotentnej persystencji i testów migracji przed jakimkolwiek testem zewnętrznym.
- Commit dokumentacji płatności: `2aeb42945ff8ad12dcdb8fd8f52dfe2161388137`; roadmap checkpoint: `8619a44849888d1f2ea3af36fc7c92b3dcce9214`; changelog checkpoint: `ead2925ad82e8a45ff50ab9f95c0766842440db5`.
- Te zmiany są dokumentacyjne. Nie zmieniają kodowego adaptera Stripe ani nie oznaczają ukończenia płatności PayPal.


## 2026-12-26 — Izolowany test odtwarzania kopii

- Na dokładnym źródle kodowym z artefaktu SHA `1202e1e9` wykonano niezależny drill w tymczasowym katalogu: SQLite backup → zmiana danych → restore → odczyt pierwotnego stanu — PASS.
- Wykonano directory ZIP backup → zmiana i dodanie plików → restore przez swap → odczyt przywróconych plików i brak plików niezapisanych w backupie — PASS.
- Podano uszkodzone archiwum ZIP: restore zakończył się błędem, istniejący katalog docelowy i sentinel pozostały nienaruszone — PASS.
- To jest lokalny test w izolowanym sandboxie. Nie zastępuje testu na fizycznym PC, odtworzenia produkcyjnej bazy, testu po awarii hostingu ani pomiaru RPO/RTO; te bramki pozostają otwarte.


## 2026-12-26 — PayPal Sandbox kodowo i trwała orkiestracja agentów

- Repozytorium: Shvvit/ai-agent; branch: work/pc-first-no-model; nie zmieniono master, nie scalono PR #4 i nie wdrożono Cloud.
- PayPal: dodano api/paypal_gateway.py z OAuth, PayPal Orders v2, deterministycznymi UUID PayPal-Request-Id, blokadą Live, walidacją approval URL, capture po powrocie, kontrolą amount/currency/custom_id/reference_id i oficjalną weryfikacją webhooków przez PayPal verify-webhook-signature.
- Cloud: nowe checkouty tworzą provider=paypal; dodano migrację istniejących payment_requests/payment_events, unikalne identyfikatory PayPal, capture endpoint związany z sesją/tenantem/zamówieniem i atomowe settlement event+ledger+order. Stare Stripe requesty są oznaczane stripe_legacy i pozostają obsługiwane wyłącznie przez legacy webhook.
- Panel: sprawdza hosty PayPal Sandbox/Live i po powrocie z PayPal wywołuje uwierzytelniony capture endpoint; UI nie oznacza zamówienia jako opłaconego bez webhooka.
- Testy PayPal: nowe mocked testy OAuth, tworzenia zamówień, capture, walidacji kwot/walut/identyfikatorów, webhooków, awarii, przekierowań, autoryzacji właściciela zamówienia i tenant isolation; dodano PostgreSQL settlement/idempotency integration tests. CI dla finalnego SHA nie jest jeszcze potwierdzone.
- Agent orchestration: dodano agents/run_store.py w istniejącej bazie astra.db, bounded task/output storage, hash SHA-256, listę metadanych, retencję 500 rekordów, chmod 0600 na POSIX i godzinny lease. CLI: /orchestrations i /orchestration-resume. Retry ponawia całe zadanie i jest ograniczony do specjalistów bez workspace capabilities; general/planner są odrzucani.
- Dokumentacja: README, .env.example, render.yaml, docs/PROJECT_TREASURY_PAYMENTS.md, docs/STRIPE_SANDBOX_SETUP.md, docs/WEBSITE_CUSTOMER_FLOW.md, docs/ARCHITECTURE.md, docs/AGENTS.md, docs/SECURITY.md, docs/MODULE_CATALOG.md i docs/ROADMAP.md zostały zsynchronizowane z implementacją.
- Kodowe checkpointy w tej sesji: PayPal gateway 647a66ae; Cloud API 52fa6a51; panel d09d0ba8; PostgreSQL tests 356714dc; PayPal tests f86a9246; orchestration store 73a72c15; orchestrator c755e2dc; CLI 8426fec2. Końcowe CI na aktualnym HEAD pozostaje wymagane.
- Brak danych PayPal, połączeń zewnętrznych, rzeczywistych transakcji, deployu produkcyjnego i operacji finansowych.
- Pozostałe: zewnętrzny PayPal Sandbox E2E; Windows reparse-point/TOCTOU; pełny generator aplikacji/sklepów; checkpointy per krok i model budgets per role; browser/desktop E2E; produkcyjny restore/RPO/RTO; odbiór fizycznego PC; Cloud/legal/monitoring readiness.


## 2026-12-26 — Końcowy raport CI dla PayPal Sandbox i trwałej orkiestracji

- Aktualny zweryfikowany HEAD: ca82a82744a1aad021a4edc00f871f79687ee9dc; repo Shvvit/ai-agent; branch work/pc-first-no-model.
- GitHub Actions push i PR dla Astra tests, Astra Windows installer i Astra macOS compatibility zakończyły się PASS.
- Testy: Linux 3.12 — 1090 passed/11 skipped; Linux 3.13 — 1090/11; Windows 3.12 — 1060/41; Windows 3.13 — 1060/41; macOS 3.12 — 1085/16; macOS 3.13 — 1085/16. PostgreSQL 16 integration — 11 passed.
- Windows installer build, verify, install/run/uninstall smoke i kontrola bezpieczeństwa danych deinstalacji — PASS. Wheel install, CLI startup, worker entry point and uninstall smoke — PASS.
- Demo Product Factory artifact independently inspected: outer ZIP 1766 B, inner ZIP 1646 B; entries index.html 2815 B and manifest.json 159 B; CRCs readable.
- Lokalny compileall — PASS; 56 testów PayPal/orchestrator/run-store — PASS. Pełny lokalny pytest w model runtime zakończył się 1089 passed/11 skipped i jednym timeoutem w istniejącym FIFO subprocess test (limit 3 s); ten sam pełny zestaw w CI Linux/Windows/macOS PASS.
- Kodowe funkcje dodane w tym etapie: PayPal Sandbox checkout/capture/webhook/PostgreSQL settlement; legacy Stripe preservation; authenticated panel return; durable local orchestration history and safe whole-run retry.
- Ograniczenia: brak skonfigurowanego konta PayPal Sandbox i zewnętrznego E2E; Live disabled; brak Cloud production deployment; Windows reparse-point/TOCTOU nadal wymaga osobnego hardeningu; Product Factory nadal nie jest pełnym generatorem sklepów/aplikacji; brak checkpointów per krok agentów; brak fizycznego PC acceptance i produkcyjnego restore/RPO/RTO.
- PR #4 pozostaje OPEN, base master, nie scalono. master nietknięty. Brak wdrożeń, realnych płatności, zakupów, transakcji i kontaktu z klientami.


## 2026-12-26 — Windows Product Factory hardening and final CI checkpoint

- Ostatni w pełni zweryfikowany kodowy SHA: 342f2797962313263fee069b315efc371db86150; repo Shvvit/ai-agent; branch work/pc-first-no-model; PR #4 OPEN do master, niescalony.
- Po kodowym SHA 342f279 wykonano wyłącznie dokumentacyjne commity: 5f70afc (roadmap), 4266f53 (module catalog), c6ddf38 (security), 6642cc9 (changelog), 665db37 (project state). Nie zmieniały one kodu aplikacji; CI dla dokumentacyjnego HEAD jest kolejkowane, a pełne CI dla kodowego SHA 342f279 zakończyło się PASS.
- Windows Product Factory: dodano native handle-based read path. Pinned trusted workspace/product directory handles, FILE_FLAG_OPEN_REPARSE_POINT, final path containment, file identity/size/mtime check before/after read; rejects final file reparse, parent symlink escape and product-root reparse. Zachowano legacy compatibility dla artefaktów w katalogu workspace.
- Windows test failures w pierwszej próbie (5) zostały naprawione: message expectations, trusted root in direct test, legacy artifact path handling. Kolejne pełne testy Windows 3.12/3.13 — PASS.
- GitHub Actions push i pull_request: Astra tests — PASS; Astra Windows installer — PASS; Astra macOS compatibility — PASS.
- Linux Python 3.12/3.13: 1090 passed, 11 skipped. Windows Python 3.12/3.13: 1065 passed, 41 skipped. macOS Python 3.12/3.13: 1085 passed, 21 skipped. PostgreSQL 16 integration: 11 passed.
- Windows installer verification/build, PowerShell syntax, package smoke, CLI startup, worker entry point, uninstall data-safety check, dependency audit and demo Product Factory package — PASS.
- Lokalnie na dokładnym źródle SHA 342f: compileall exit 0; pełny pytest **1090 passed, 16 skipped, 0 failed**. 5 dodatkowych skipów dotyczą platformowych testów niedostępnych w lokalnym runtime; Windows CI uruchomił dedykowane testy reparse-point.
- Demo artifact niezależnie zweryfikowany: outer ZIP 1766 B, inner ZIP 1646 B; index.html 2815 B, manifest.json 159 B; CRC odczytane poprawnie.
- Pozostałe ograniczenia: Windows directory enumeration nadal nie jest w pełni handle-relative; zewnętrzny PayPal Sandbox E2E wymaga danych konta i osobnej zgody; Cloud production deployment brak; pełny generator sklepów/aplikacji i checkpointy per-step agentów pozostają otwarte; fizyczny PC acceptance i produkcyjny restore/RPO/RTO nadal wymagane.
- Nie wykonano merge, deploy, live payment, transakcji, zakupów ani kontaktu z klientami. master nietknięty.


## 2026-12-26 — Checkpointy orkiestracji i ochrona hardlinków

- Baza zmian: Shvvit/ai-agent, branch work/pc-first-no-model; wejściowy HEAD 6250e5b33fe1c10ea8702432466effcd1829d0e7. PR #4 pozostaje otwarty i niescalony; master nietknięty.
- AgentRunStore: dodano checkpointy per rola, ograniczony zapis wyników, heartbeat lease co 60 sekund i wznowienie tylko niedokończonych ról. Ukończone wyniki pozostają zachowane.
- AgentManager: dodano callbacks start/complete dla trybu sekwencyjnego i równoległego; równoległe futures są zbierane do końca, aby zapisać wszystkie udane checkpointy nawet przy błędzie innej roli.
- Product Factory: czytniki POSIX i Windows odrzucają pliki z wieloma hardlinkami. Windows używa istniejącego handle-pinned readera z kontrolą reparse point i final-path containment; path-based scandir pozostaje osobnym ryzykiem TOCTOU.
- Testy dodane: sekwencyjny partial resume, równoległy partial resume, checkpoint state validation, heartbeat, hardlink.
- Lokalna weryfikacja na dokładnym źródle artefaktu 342f279 z nowymi zmianami: compileall PASS; pytest 1096 passed, 16 skipped, 0 failed (31,68 s). Windows-specific cases pozostają pominięte w Linux runtime.
- Windows CI i wszystkie workflow finalnego SHA pozostają wymagane. Nie wykonano zewnętrznego PayPal Sandbox E2E, fizycznego PC acceptance, Cloud deployment, Live payment ani merge.


## 2026-12-26 — Windows handle-relative directory enumeration

- Zastąpiono Windows path-based scandir enumeracją FileIdBothDirectoryInfo przez GetFileInformationByHandleEx na przypiętych uchwytach katalogów.
- Dodano obsługę restart/continuation, bounded buffer retry, walidację nazw, odrzucanie reparse-point/device entries, kontrolę final path zagnieżdżonych katalogów oraz zachowanie limitów zasobów.
- Dodano Windows-only test junction escape korzystający z rzeczywistej ścieżki BusinessPipeline.list_product_assets.
- Lokalny Linux runtime: compileall PASS; pełny pytest na dokładnym źródle bazowym plus nowy helper: 1096 passed, 17 skipped, 0 failed. Test Windows enumeracji jest pominięty na Linux.
- Windows CI dla poprzedniego SHA 7498f62 zakończył się PASS; nowy helper wymaga odrębnego Windows CI przed akceptacją.


## 2026-12-26 — Workspace path guard: Windows junctions

- Rozszerzono resolve_confined_path o odrzucanie junction components na Windows przez Path.is_junction (z bezpiecznym getattr fallback dla innych wersji Pythona).
- Dodano Windows-only regresję tworzącą junction poleceniem mklink /J i sprawdzającą, że dostęp do pliku przez junction jest blokowany.
- Poprzedni checkpoint bc48bcb: push CI Astra tests (Linux/Windows Python 3.12/3.13), macOS compatibility i Windows installer — PASS. Nowy test junction wymaga ponownego CI.


## 2026-12-26 — Bieżący checkpoint po Windows junction path guard

- Repozytorium: `Shvvit/ai-agent`; branch: `work/pc-first-no-model`; kodowy SHA odbioru: `491b3ceba0ad5a2d2119b12b2a9ef00f4fc590b9`.
- Dodano do `security/path_guard.py` odrzucanie komponentów Windows junction przez `Path.is_junction` (z bezpiecznym fallbackiem) oraz Windows-only test tworzący rzeczywisty junction i sprawdzający blokadę dostępu.
- CI push i pull_request dla dokładnego kodowego SHA zakończyło się PASS: Astra tests (runy `52014518225`, `52014522207`), macOS compatibility (`52014518226`, `52014522237`) oraz Windows installer (`52014518299`, `52014522304`). Wszystkie sześć workflow zakończyło się success.
- W Astra tests PASS: Linux/Windows Python 3.12/3.13, PostgreSQL/cloud integration, source bundle/audit oraz demo package verification. macOS Python 3.12/3.13 PASS. Windows installer verify/build/smoke/uninstall data-safety PASS.
- Dokumentacja katalogu modułów została zsynchronizowana: orkiestracja zapisuje checkpoint każdego ukończonego kroku; Product Factory ma Windows handle-relative enumeration i junction rejection. Commit synchronizacji katalogu: `6e23069253179a6fc9ace52cdc449258a4f22286`.
- Granica bezpieczeństwa: `resolve_confined_path` nie eliminuje TOCTOU samodzielnie. Operacje podatne na równoległą modyfikację muszą nadal korzystać z descriptor-relative lub pinned-handle open/read. Nie deklarować pełnej ochrony całego workspace na podstawie samego path guard.
- Otwarty zakres produktu: pełny generator aplikacji/sklepów, pełne testy browser/desktop E2E, zewnętrzny PayPal Sandbox E2E, produkcyjny Cloud/monitoring, restore rehearsal i RPO/RTO, legal/privacy readiness oraz odbiór na fizycznym PC. Live payments pozostają wyłączone.
- PR #4 nadal OPEN do `master`; nie wykonano merge, deploy, transakcji ani operacji płatnych. `master` nietknięty.
- Następny etap po osobnym poleceniu: kontynuacja Product Factory w kierunku generatora pełnych aplikacji/sklepów oraz testów E2E, bez aktywowania zewnętrznych usług.


## 2026-12-26 — Odbiór Windows junction guard i punkt wznowienia
- Zweryfikowany branch: work/pc-first-no-model; HEAD: 1e9503d782bc87ee8db52dd50d9b0b91f5a6e8a3. Poprzedni kodowy SHA 491b3ce został już wcześniej zaakceptowany; późniejsze commity 6e23069 i 1e9503d są dokumentacyjne.
- Dla dokładnego HEAD 1e9503d trzy wymagane workflow push zakończyły się PASS: Astra tests run 52015058262, macOS compatibility run 52015058366, Windows installer run 52015058253. Dodatkowe równoległe runy push również PASS: 52015054588, 52015054573, 52015054570. Weryfikacja obejmuje więc aktualny HEAD, mimo że kodowy test junction został dodany w 491b3ce.
- Weryfikacja historii: 491b3ce jest kodowym commitem Windows junction path guard; 6e23069 synchronizuje katalog modułów i dokumentuje Windows handle-relative enumeration/checkpointy; 1e9503d zapisuje odbiór Windows junction i granicę TOCTOU. Nie ma nowego kodu po 491b3ce w tej serii.
- Nie zwiększono licznika milestone: sukces CI potwierdza blok Windows junction/handle enumeration, ale nie kompletność całego projektu ani pełnego generatora aplikacji/sklepów.
- Następny blok kolejki: przeanalizować Product Factory generator i istniejące szablony/kontrakty; zbudować pełny, deterministyczny generator statycznej strony/aplikacji z walidowanym manifestem i testami golden/adversarial, bez modeli, usług zewnętrznych, hostingu ani publikacji. Nie deklarować sklepu/pełnej aplikacji, jeśli obsługiwane są tylko strony statyczne.
- Otwarte luki: pełny generator sklepów/aplikacji; browser/desktop E2E; zewnętrzny PayPal Sandbox E2E; Cloud production/legal readiness; fizyczny PC acceptance; produkcyjny restore/RPO/RTO; idempotencja handlerów ze skutkami zewnętrznymi. Live payments, deployment, merge i kontakt z klientami pozostają wyłączone.
- Następny krok techniczny: audyt istniejącego generatora, szablonów i testów Product Factory; wybrać najmniejszy kompletny kontrakt generatora, implementować go wraz z testami i aktualizacją dokumentacji, następnie pełne CI dla końcowego SHA.


## 2026-12-26 — Product Factory: deterministyczny generator statycznych aplikacji

- Branch roboczy: `work/pc-first-no-model`; wejściowy HEAD `3fb16bd9e0d54f1be52b8c793b1a047c9bae319c`.
- Dodano zamknięty kontrakt manifestu v1 i renderer statycznych aplikacji z 1–8 widokami kotwicowymi, lokalnymi motywami, sekcjami i listami; tekst jest escapowany, brak dynamicznego kodu, formularzy i zewnętrznych zasobów.
- Zintegrowano `BusinessPipeline.build_static_application`, atomowy zapis HTML i `assets/application-manifest.json`; manifest wiąże specyfikację i HTML przez SHA-256 oraz wchodzi do ZIP v2.
- Dodano testy deterministyczności, adversarial manifestów, limitów, QA HTML, integracji pipeline i weryfikacji ZIP v2.
- Status testów: oczekuje na CI dla nowego SHA; nie deklarować PASS przed wynikami.
- Ograniczenia: to statyczna aplikacja bez backendu, kont, zapisu danych, dynamicznych integracji i płatności. Browser E2E, fizyczny odbiór PC, Cloud/legal readiness, zewnętrzny PayPal Sandbox E2E i produkcyjny restore/rollback wymagają osobnych warunków/zgód.


## 2026-12-26 — CLI i demo Product Factory dla statycznych aplikacji

- Bazowy, zweryfikowany generator: `18254f52d4fe9eebf7d5a58879cfb423b062078e`.
- Dodano planowaną integrację CLI `/product-application <id> | <manifest.json>` z lokalnym odczytem FileManager, limitem 64 KiB, ochroną traversal/symlink i wpisem do audit log.
- Demo Northline Home zostało przeniesione na 2-widokowy generator statycznej aplikacji; paczka v2 musi zawierać `assets/application-manifest.json`, a test weryfikuje manifest i SHA-256.
- Dodano `docs/STATIC_APPLICATION_MANIFEST.md` z kontraktem schema v1, limitami, przykładem i granicami funkcjonalnymi.
- Status testów nowych zmian CLI/demo: oczekuje na CI dla nowego SHA. Nie deklarować PASS przed wynikami.
- Brak wdrożenia, publikacji, danych klientów i płatności Live.


## 2026-12-26 — Checkpoint Product Factory CLI i końcowego CI

- Repozytorium: `Shvvit/ai-agent`; branch: `work/pc-first-no-model`; kodowy HEAD: `0dc6a0f7f82de9305fa5783efa41c9c08081bf37`. PR #4 pozostaje OPEN do `master`; nie wykonano merge.
- Product Factory ma deterministyczny generator statycznych aplikacji wielowidokowych, manifest schema v1, SHA-256 specyfikacji/HTML, integrację z BusinessPipeline i ZIP v2 oraz CLI `/product-application` z lokalnym odczytem manifestu ograniczonym do 64 KiB, ochroną ścieżek i audit log.
- Dla dokładnego HEAD PR workflow zakończyły się PASS: Astra tests run `52018851767` (Linux/Windows Python 3.12/3.13, PostgreSQL/cloud integration, demo package), macOS compatibility run `52018851751` (Python 3.12/3.13), Windows installer run `52018851763` (verify/build/install-start smoke/uninstall data safety).
- Push workflow Astra tests `52018847799` i macOS `52018847826` zakończyły się PASS. Push Windows installer run `52018847820` miał zakończony verify i build, ale smoke-test/uninstall i końcowy status pozostawały w toku w chwili tego checkpointu. Nie przedstawiać push installer jako zakończonego.
- Dodano testy CLI dla poprawnego manifestu, traversal, błędnego JSON, duplikatów kluczy i nadmiernego zagnieżdżenia; pełne PR CI dla dokładnego SHA przeszło.
- Nie wolno utożsamiać statycznego generatora z pełnym generatorem sklepów/aplikacji: brak backendu runtime, kont, trwałego zapisu danych, dynamicznych integracji i płatności sklepowych.
- Katalog modułów nadal raportuje 1/14 ready_local (7,1%), 12 partial i 1 disabled. To metryka statusów modułów, nie procent funkcji ani procent całego projektu.
- Nadal wymagane: odbiór na fizycznym PC, browser/desktop E2E, restore/rollback drill, pełny adversarial audit, zewnętrzny PayPal Sandbox E2E (tylko po konfiguracji i zgodzie), dane/polityki/legal review przed danymi klientów. Produkcyjny cloud i płatności Live pozostają wyłączone.
- Bezpieczeństwo i granice: public registration false; PayPal Live false; AI Gateway disabled; brak wdrożenia, transakcji, kontaktu z klientami i przesyłania prywatnych danych poza uzgodnioną infrastrukturę. `master` nietknięty.


## 2026-12-26 — Odbiór końcowy Product Factory static application + CLI/demo

- Zweryfikowany kodowy SHA: `0dc6a0f7f82de9305fa5783efa41c9c08081bf37` na `work/pc-first-no-model`.
- Pełne workflow push i PR PASS: Astra tests (`52018847799`, `52018851767`), macOS compatibility (`52018847826`, `52018851751`), Windows installer (`52018847820`, `52018851763`).
- Testy: Linux Python 3.12/3.13 — 1117 passed, 18 skipped na każdej wersji; Windows Python 3.12/3.13 — 1094 passed, 41 skipped na każdej wersji; macOS Python 3.12/3.13 — 1112 passed, 23 skipped na każdej wersji.
- PostgreSQL/cloud integration — PASS. Wheel/package smoke (instalacja, CLI startup, worker entry point, uninstall) — PASS. Windows PowerShell validation, installer build i smoke-test instalacji/deinstalacji — PASS.
- Demo Northline Home wygenerowane rzeczywistym pipeline i niezależnie zweryfikowane: 2331 B, SHA-256 `ff1f73d90387241125a9af7bd2b55f312203f34c31cf1ef4883b3ffd6ea7f52f`, `verified: true`; paczka zawiera `assets/application-manifest.json`.
- Nowy generator jest deterministyczny, ograniczony manifestem schema v1, bez JavaScript, formularzy, zewnętrznych zasobów, backendu i płatności. CLI czyta manifest tylko z workspace (64 KiB), odrzuca traversal, zbyt duże pliki, duplikaty kluczy i nadmierne zagnieżdżenie JSON.
- PR #4 pozostaje OPEN, niescalony; base `master` SHA `a166e1b5130a9b9b3ab26b212f270d657daab659`. Nie zmieniano `master`, nie wdrażano Cloud i nie aktywowano płatności.
- Pozostałe bramki: ręczny odbiór przeglądarkowy/responsywności i fizyczny PC; pełny dynamiczny backend/sklep; public Cloud/legal readiness; zewnętrzny PayPal Sandbox E2E; produkcyjny backup/restore/rollback; potwierdzony klient i przychód. Wymagają urządzenia, danych właściciela, credentials lub osobnej zgody.


## 2026-12-26 — CRM: append-only decyzje ofertowe i rewizje zakresu

- Dodano tabele `proposal_decisions` i `proposal_revisions` z triggerami blokującymi UPDATE/DELETE.
- `ProposalManager.update_status` wymaga jawnego potwierdzenia `APPROVE` albo `REJECT`; w tej samej transakcji zapisuje decyzję, aktora, SHA-256 migawki całej oferty i zakresu oraz zdarzenie CRM.
- `verify_decision` wykrywa zmianę zakresu, rezultatów, ceny, waluty, lead_id lub statusu po zapisaniu decyzji.
- `create_revision` tworzy nowy szkic wyłącznie na podstawie zatwierdzonej i zweryfikowanej oferty; poprzednia oferta pozostaje niezmieniona, a relacja i opis zmiany trafiają do append-only rejestru.
- CLI: `/proposal-revise` i `/proposal-history`; `/proposal-decide` przekazuje dokładne potwierdzenie do warstwy domenowej.
- Granica: jest to lokalny rejestr decyzji właściciela, nie podpis klienta ani dowód zewnętrznej akceptacji. Nie wysyła ofert i nie zmienia statusu płatności.
- Testy nowego zakresu oczekują na pełne CI; nie oznaczać jako PASS przed odbiorem.


## 2026-12-26 — Odbiór CRM decision ledger + pełnego CI

- Zweryfikowany kodowy SHA: `c521c5ad25db2a0fa6bf0f3cc76b18631c56c5bd` na `work/pc-first-no-model`.
- Wszystkie workflow push i PR PASS: Astra tests (`52020633863`, `52020639333`), macOS compatibility (`52020633881`, `52020639346`), Windows installer (`52020633906`, `52020639313`).
- Testy: Linux Python 3.12/3.13 — 1124 passed, 18 skipped na każdej wersji; Windows Python 3.12/3.13 — 1101 passed, 41 skipped na każdej wersji; macOS Python 3.12/3.13 — 1119 passed, 23 skipped na każdej wersji.
- PostgreSQL/cloud integration, wheel/package smoke (CLI startup, worker, uninstall), dependency audit oraz Windows installer build/smoke-test — PASS.
- Demo Northline Home: ZIP 2331 B, SHA-256 `ff1f73d90387241125a9af7bd2b55f312203f34c31cf1ef4883b3ffd6ea7f52f`, `verified: true`.
- CRM decision ledger: 4 SQLite triggers append-only; jawne potwierdzenie decyzji, snapshot hashes, tamper verification, scope revision links; testy potwierdzają rollback, concurrency, append-only, Unicode i niezmienność starego zakresu.
- PR #4 pozostaje OPEN i niescalony do `master`; master SHA `a166e1b5130a9b9b3ab26b212f270d657daab659` bez zmian.
- Rejestr CRM jest lokalnym potwierdzeniem decyzji właściciela, nie podpisem klienta ani dowodem zewnętrznej akceptacji. Wysyłka ofert, płatności i wdrożenia pozostają wyłączone.
- Nadal otwarte: dynamiczny backend/sklep, browser E2E i ręczny odbiór PC, Cloud/legal readiness, zewnętrzny PayPal Sandbox E2E, produkcyjny backup/restore/rollback, pierwszy klient i przychód.


## 2026-12-26 — Windows asset traversal race test acceptance

- Zweryfikowany kodowy SHA: `1db3bff0bcd3422dd0960a08a69247ece20985e4` na `work/pc-first-no-model`.
- Nowy test Windows przypina uchwyt katalogu podczas enumeracji i próbuje zmienić nazwę katalogu nadrzędnego; Windows blokuje podmianę, a odczyt pliku kończy się poprawnie.
- Pełne workflow push i PR PASS: Astra tests (`52021444534`, `52021448715`), macOS compatibility (`52021444522`, `52021448692`), Windows installer (`52021444511`, `52021448703`).
- Test matrix: Linux Python 3.12/3.13 — 1124 passed, 19 skipped; Windows Python 3.12/3.13 — 1102 passed, 41 skipped; macOS Python 3.12/3.13 — 1119 passed, 24 skipped.
- PostgreSQL/cloud integration, demo package, wheel/package smoke, dependency audit, Windows installer build and install/uninstall smoke — PASS.
- Wniosek: handle-relative Windows directory enumeration i podstawowa ochrona przed rename race są potwierdzone CI. Szersze adversarial testy ZIP/auth oraz ręczny odbiór PC pozostają otwarte.
- `master` nietknięty; PR #4 nadal OPEN i niescalony.


## 2026-12-27 — Audyt wznowienia: backup/restore CRM i aktualny CI

- Aktualny punkt odniesienia: `76fa78763d916e875de7b48e80a8034200b10a92` na gałęzi `work/pc-first-no-model`; PR #4 pozostaje otwarty i niescalony do `master`.
- Od poprzedniego potwierdzonego checkpointu `1db3bff0bcd3422dd0960a08a69247ece20985e4` dodano testy regresyjne kopii/odtworzenia dla granic ścieżek Windows, kolizji case-fold, uprawnień prywatnych katalogów/archiwów i odrzucania plików specjalnych. Zmiany w tym bloku obejmują testy oraz dokumentację; nie stanowią implementacji nowego backendu.
- Dla dokładnego HEAD `76fa78763d916e875de7b48e80a8034200b10a92` wymagane workflow są w toku: Astra tests PR `52022434088`, macOS compatibility PR `52022434101`, Windows installer PR `52022434087`; równoległe runy push: Astra tests `52022429208`, Windows installer `52022429179`, macOS compatibility `52022429152`. W chwili audytu testy Linux/Windows/macOS i cloud integration nie miały końcowych konkluzji. Nie zaliczać tego checkpointu jako CI PASS.
- Wykonane odczyty nie potwierdzają uruchomienia lokalnego pytest ani rzeczywistego odtworzenia środowiska PC. Testy backup/restore z CI i wcześniejszy lokalny round-trip nie zastępują ręcznego restore drill na docelowym komputerze ani pomiaru RPO/RTO.
- Pozostają otwarte: dynamiczny backend i pełny sklep/aplikacja, browser/desktop E2E, fizyczny odbiór PC, aktualizacja/rollback, niezależny red-team/security review, PayPal Sandbox E2E po konfiguracji i zgodzie, Cloud/legal readiness oraz potwierdzony klient/przychód.
- Granice bezpieczeństwa pozostają bez zmian: `master` nietknięty, brak merge, brak produkcyjnego deployu, Live payments, transakcji, kontaktu z klientami i przesyłania prywatnych danych poza uzgodnioną infrastrukturę.


## 2026-12-27 — Planner input validation hardening

- Added bounded input validation to `Planner.create_plan`: text type, non-empty normalized content, valid UTF-8 and a 255 KiB payload ceiling (leaving room for the planner prompt under BaseAgent's 256 KiB task limit).
- Added regression tests for invalid type, whitespace-only input, lone surrogate Unicode, oversized input and successful normalization.
- CI for the resulting code SHA is pending; this change has not been locally executed in this environment.


## 2026-12-27 — Checkpoint autonomicznego domykania: walidacja wejścia planisty

- Audyt branchy: trzy commity kodowe dotyczące walidacji planisty są potomkami punktu 76fa78763d916e875de7b48e80a8034200b10a92. Następnie dodano trzy commity dokumentacyjne tego checkpointu; aktualny branch jest więc łącznie 6 commitów ahead od wskazanego punktu i nie jest za nim. master pozostaje poza zakresem zmian.
- W tych trzech commitach zmieniono wyłącznie agents/planner.py, tests/test_agents.py i dokumentację (PROJECT_STATE.md, CHANGELOG.md, docs/ROADMAP.md, docs/STAGE1_ACCEPTANCE.md).
- Zaimplementowana walidacja planisty odrzuca wartości nietekstowe, puste dane, niepoprawne UTF-8 (np. lone surrogate) i zadania większe niż 255 KiB; normalizuje białe znaki przed zbudowaniem promptu. Test regresyjny sprawdza te przypadki i ograniczenie promptu do 256 KiB.
- Kod i test zostały odczytane z gałęzi GitHub. Nie wykonano ich lokalnie w tej sesji.
- Pełne trzy workflow dla poprzedniego SHA 76fa78763d916e875de7b48e80a8034200b10a92 zakończyły się PASS (Astra tests 52022434088, macOS 52022434101, Windows installer 52022434087). Wyniki te NIE obejmują trzech nowszych commitów ani walidacji planisty.
- Następny wymagany krok: uruchomić/odebrać wszystkie trzy workflow dla aktualnego kodu; po PASS kontynuować kolejkę z pełnym audytem i brakującymi testami. Nie zwiększać procentu gotowości na podstawie samego dodania kodu.
- Pozostałe bramki niezmienione: manualny odbiór docelowego PC, desktop/browser E2E, rzeczywisty restore/rollback drill, niezależny red-team/privacy review, zewnętrzny PayPal Sandbox E2E po konfiguracji i zgodzie, Cloud/legal readiness oraz potwierdzony klient/przychód.
- Bez merge do master, deployu, aktywacji Live payments/AI Gateway, zakupów API, transakcji i kontaktu z klientami.


- Po zapisaniu checkpointu sprawdzono workflow dla końcowego commita dokumentacyjnego 7caa8190cc936e57e8c3338c3c49da5315603537: narzędzie odczytu nie zwróciło runów push ani pull_request. Nie ma więc dowodu CI dla aktualnego HEAD; nie zaliczać najnowszego kodu jako przetestowanego.


## 2026-12-27 — Cloud request lifecycle hardening

- Removed hidden job execution from authenticated GET /api/cloud/orders; the endpoint now only lists the authenticated user's orders.
- PayPal checkout now validates ASTRA_PUBLIC_BASE_URL (HTTPS, no credentials/path/query/fragment) before persisting a payment request.
- Added regression tests proving GET does not invoke the worker and invalid checkout configuration creates no payment request.
- Source and tests were committed to work/pc-first-no-model. GitHub Actions for the resulting code have not yet been observed; do not mark the change accepted until exact-head CI passes.
- No local pytest execution is available in this session. No live PayPal calls, payment capture, deploy or customer-data handling were performed.


## 2026-12-27 — Static application CTA destination hardening

- Static application manifests now accept external CTA URLs only when they use HTTPS on port 443 (or the default port), contain a syntactically valid DNS name or globally routable IP literal, and have no embedded credentials.
- Literal non-global IP destinations and localhost/local/internal/LAN hostnames are rejected; in-app anchors remain supported.
- Regression tests cover localhost, loopback/private IPv4, loopback IPv6, internal DNS suffixes, non-standard ports and a valid public HTTPS host.
- The validator does not resolve DNS; public hostnames may later change routing. This limitation is documented.
- CI for the exact combined branch head remains pending. No local pytest execution is claimed.


## 2026-12-27 — Durable orchestration resource bound

- AgentRunStore now limits the database to 16 simultaneously active orchestration runs, counting across local processes.
- Admission uses BEGIN IMMEDIATE so the active-count check and insert are serialized.
- Added regression coverage for limit rejection and capacity reuse after a run becomes terminal.
- Exact-head CI is pending; no local pytest run is claimed.

- Added a two-thread SQLite regression test demonstrating serialized admission when two local callers race for the final active-run slot.


- Resume admission is covered by the same transactional active-run cap. New-run admission marks expired/missing-lease runs failed but resumable, releasing stale capacity. Regression tests cover stale-lease recovery and rejecting a resume while the active limit is full.


## 2026-12-27 — Cloud order status integrity

- CloudStore.update_status now locks the order row and enforces guarded transitions from new to reviewed to proposal to won, with lost available from open states.
- Same-state retries are idempotent; terminal statuses cannot be reopened through the status endpoint.
- Added PostgreSQL integration tests for skipped transitions, valid progression, same-state retries and terminal-state protection.
- This is code and integration-test coverage; exact-head CI remains pending.

- Updated the Cloud admin panel to present only valid next statuses from the server-side state machine and hide the control for terminal orders.


## 2026-12-27 — Exact-head CI acceptance (code SHA e25a8be)

- Astra tests PASS: Linux Python 3.12 and 3.13 each 1138 passed / 20 skipped; Windows Python 3.12 and 3.13 each 1116 passed / 42 skipped. Package smoke tests passed on all four matrix entries; pip-audit reported no known vulnerabilities.
- PostgreSQL/cloud integration PASS: 12 passed, including guarded order transitions and payment-ledger regression cases.
- macOS compatibility PASS: Python 3.12 and 3.13 each 1133 passed / 25 skipped; package smoke tests passed and pip-audit reported no known vulnerabilities.
- Windows installer PASS: build, SHA-256 verification, silent install, application startup, silent uninstall and preservation of user data all passed. Installer artifact uploaded.
- Customer demo package job PASS.
- These results apply to code SHA e25a8be9540846a17ee9eb407115b4bf890f25c6. Subsequent documentation-only commits do not change the tested source code.

## 2026-12-27 — Public lead rate-limit isolation

- Naprawiono globalny limit formularza publicznych zapytań: limit jest teraz niezależny dla źródłowego adresu IP, zamiast używać wspólnego syntetycznego konta `public-lead`.
- Dodano osobny, ograniczony pamięciowo limiter: 10 prób na 15 minut na IP; brak `REMOTE_ADDR` działa zachowawczo jako wspólny klucz `unknown`.
- Dodano test integracyjny potwierdzający limit 10/15 min oraz to, że wyczerpanie limitu przez jednego odwiedzającego nie blokuje drugiego.
- Commity kodu/testu: `6e94b84842baffd8a54c98fb2b51080c190d1eb0`, `4d533faacfaab40bd05aedef3c7f209319ddaf9b`.
- CI dla commita kodowego jest w toku; workflow dla commita testowego są oczekujące. Nie zaliczać bloku ani nie podnosić procentu do czasu PASS wszystkich trzech workflow (Astra tests, macOS compatibility, Windows installer) na końcowym SHA.
- Brak lokalnego uruchomienia pytest w tej sesji. Bez zmian `master`, bez merge/deploy, bez aktywacji usług i płatności.

- Dodatkowo normalizowane są adresy IPv4/IPv6 przez `ipaddress.ip_address(...).compressed`; równoważne zapisy IPv6 współdzielą kubełek. Brak lub nieprawidłowy `REMOTE_ADDR` trafia do zachowawczego wspólnego kubełka `unknown`.
- Dodano testy normalizacji IPv6 oraz zachowania dla brakującego/nieprawidłowego adresu źródłowego.
- Limiter pozostaje lokalny dla procesu; przy wielu instancjach wymagany jest zaufany wspólny limiter na brzegu (proxy/gateway), co pozostaje zadaniem wdrożeniowym.


## 2026-12-27 — Walidacja wejścia tokenów sesji Cloud
- Utwardzono parsowanie cookie sesji: akceptowany jest wyłącznie 43-znakowy token base64url (32 losowe bajty bez paddingu); błędne wartości są odrzucane przed odpytywaniem PostgreSQL.
- Utwardzono CSRF: brakujący, nie-ASCII lub źle sformatowany token daje kontrolowany błąd uprawnień zamiast nieobsłużonego błędu kodowania i odpowiedzi 503.
- Dodano regresje dla błędnego cookie, pięciu wariantów błędnego CSRF i zgodności prawidłowego tokenu/cookie.
- Weryfikacja CI dla nowego SHA oczekuje na uruchomienie; nie podnosić milestone przed PASS.


## 2026-12-27 — Wspólna kanonikalizacja adresu peer Cloud
- Ujednolicono identyfikację adresu źródłowego dla limitów logowania/rejestracji i publicznego formularza leadów.
- Kanonikalizacja obejmuje równoważne zapisy IPv6 oraz IPv4-mapped IPv6, które współdzielą kubełek z natywnym IPv4.
- Brakujące i błędne REMOTE_ADDR trafiają do wspólnego kubełka awaryjnego; nagłówki X-Forwarded-For nadal nie są zaufane.
- Dodano testy obejścia limitu przez alternatywny zapis IPv6, IPv4-mapped IPv6 oraz błędne/brakujące IP. CI dla końcowego SHA pozostaje warunkiem zaliczenia.


## 2026-12-27 — Korekta regresji testów Cloud
- Pierwsze uruchomienie CI na SHA 74e268bdc5cd0c27a7d8a1fa83d843dc9a0f0999 ujawniło sześć błędów NameError w nowych testach CSRF (brak importu token_hash); logika testowanych ścieżek nie została jeszcze uznana za zaliczoną.
- Wspólny import testowy został uzupełniony. Wymagane jest ponowne pełne CI dla nowego SHA; poprzednie wyniki 1145 passed / 20 skipped nie są wynikiem końcowym z powodu sześciu błędów test harness.


## 2026-12-27 — Odbiór dokładnego HEAD i granice ukończenia

- Zweryfikowany branch: `work/pc-first-no-model`; dokładny HEAD: `0dc9c2b9c4f086402295a053eee961dccc294b4d`.
- Dla dokładnego HEAD zakończyły się sukcesem wszystkie trzy wymagane workflow:
  - Astra tests: run `52091189255` — success.
  - Astra macOS compatibility tests: run `52091189251` — success.
  - Astra Windows installer: run `52091189262` — success.
- Dodatkowe równoległe próby workflow dla tego samego SHA zawierały anulowany run; nie zmienia to wyniku trzech kompletnych, zakończonych sukcesem workflow wymienionych wyżej.
- PR #4 pozostaje otwarty i nie został scalony. Nie zmieniano `master`, nie wdrażano usług i nie wykonywano płatności.
- Odbiór CI dla aktualnego HEAD jest zaliczony. Nie oznacza to 100% gotowości całego produktu: nadal wymagane są manualny odbiór desktopu/przeglądarki na docelowym PC, test backup/restore/rollback, zatwierdzone i zweryfikowane środowisko cloud, wspólny limiter dla wielu instancji, niezależny audyt bezpieczeństwa oraz prawne/prywatnościowe dane właściciela.
- Cloud pozostaje `NOT READY FOR PUBLIC CUSTOMER DATA`; rejestracja publiczna i płatności pozostają wyłączone. Brak potwierdzonego wdrożenia live, rzeczywistego klienta i przychodu.
- Następny krok techniczny: kontynuować implementację otwartych pozycji roadmapy wyłącznie na branchu roboczym, grupować niezależne zadania, a po każdym większym bloku ponawiać pełne CI. Ręczne i zewnętrzne bramki muszą być raportowane oddzielnie od ukończenia kodu.


## 2026-12-27 — Walidacja publicznych celów nawigacji statycznego HTML
- Zidentyfikowano rozbieżność: walidator CTA generatora statycznych aplikacji odrzucał hosty lokalne/prywatne i niestandardowe porty, natomiast ogólny inspektor jakości HTML dopuszczał je jako linki nawigacyjne.
- Ujednolicono politykę inspektora: HTTPS, port 443/default, publiczna nazwa DNS albo globalny adres IP; odrzucono localhost, lokalne suffixy, prywatne/loopback/link-local i inne nieglobalne adresy, niejednoznaczne hosty numeryczne oraz błędne etykiety DNS.
- Lokalne kotwice pozostają dozwolone. Walidator nie wykonuje DNS resolution; ograniczenie jest opisane w SECURITY.md.
- Dodano 19 przypadków regresyjnych (negatywne hosty/porty oraz pozytywne publiczne domeny, globalny IPv6 i kotwice).
- Zmiany kodu/testów: `54cbf3e`, `e1a4ea3`; dokumentacja bezpieczeństwa: `add4e1b`.
- Wymagane: pełne Astra tests, macOS compatibility i Windows installer CI dla końcowego SHA. Brak lokalnego pytest w tej sesji; nie deklarować zaliczenia przed CI.


## 2026-12-27 — Naprawa importu pytest w testach publicznych URL
- CI dla wcześniejszego SHA `9acd8a70cd7f49a7c50e13924f207f7615aa6238` wykazało błąd kolekcji testów we wszystkich platformach: `tests/test_quality.py:230` używało `@pytest.mark.parametrize`, ale moduł nie importował `pytest` (`NameError: name 'pytest' is not defined`).
- Poprawka: dodano jawny import `pytest` w `tests/test_quality.py`; nie zmieniano logiki walidatora ani asercji bezpieczeństwa.
- Commit poprawki: `2bfc33faf4f09718972f424a256b22126d415bfa`. Pełne CI dla dokładnego SHA poprawki musi zakończyć się PASS; do tego czasu blok pozostaje niezaliczony i milestone bez zmian.
- Następny krok: odebrać Astra tests, macOS compatibility i Windows installer dla SHA `2bfc33faf4f09718972f424a256b22126d415bfa`; w razie kolejnych błędów odczytać logi, poprawić przyczynę i ponowić pełny CI. Po PASS kontynuować następny blok kolejki.
- Nie wykonano lokalnego pytest; weryfikacja poprawki wymaga CI. PR #4 pozostaje otwarty i niescalony; `master` nietknięty. Brak deployu, płatności, zewnętrznych usług i kontaktu z klientami.


## 2026-12-27 — Public-origin validation for Cloud and PayPal return URLs

- Audyt dokładnego HEAD `2c9c203cfc06bd72ab958a6e1c137089fdf9ca74` wykazał, że walidacja `ASTRA_ALLOWED_ORIGIN` i `ASTRA_PUBLIC_BASE_URL` sprawdzała HTTPS, ale dopuszczała literalne adresy lokalne/prywatne i niestandardowe porty.
- Dodano wspólny walidator originu: HTTPS, brak credentials/query/fragment/ścieżki aplikacji, port domyślny 443, globalne literalne IP oraz składniowo poprawne hosty DNS; localhost i suffixy lokalne są odrzucane.
- Walidator jest używany przy starcie Cloud oraz przed utworzeniem rekordu płatności PayPal, więc błędna konfiguracja nie tworzy osieroconego pending payment request.
- Dodano 20 regresji pozytywnych/negatywnych. Walidacja nie wykonuje DNS lookup; publiczny DNS nadal wymaga kontroli wdrożeniowej.
- Weryfikacja zmian wymaga pełnego CI dla nowego SHA. Nie wykonano lokalnego pytest; nie zmieniono master, nie scalono PR i nie wykonano deployu ani płatności.


## 2026-12-27 — Odbiór Cloud public-origin hardening

- Dokładny kodowy SHA `1b1102eb192bc063480f18c8826b3c1f03dcab77` przeszedł wszystkie wymagane workflow: Astra tests run `52178387548`, macOS compatibility run `52178387615` i Windows installer run `52178387574` — wszystkie completed/success.
- Astra tests: Linux Python 3.12/3.13 po 1190 passed / 20 skipped; Windows Python 3.12/3.13 po 1168 passed / 42 skipped. macOS Python 3.12/3.13 po 1185 passed / 25 skipped. PostgreSQL/cloud integration i customer demo package — PASS.
- pip-audit nie zgłosił znanych podatności. Pakiet lokalny `astra-ai` nie jest opublikowany w PyPI i nie mógł zostać sprawdzony przez pip-audit.
- Windows installer: build, smoke-test instalacji/uruchomienia/deinstalacji i ochrona danych użytkownika — PASS; artefakt został przesłany.
- Zmiany Cloud origin / PayPal return URL uznane za zaliczone na tym kodowym SHA. PR #4 nadal otwarty i niescalony; master bez zmian; bez deployu i płatności.


## 2026-12-27 — PayPal webhook reference-binding hardening

- Audyt sprawdził ścieżkę bez `custom_id`/`invoice_id`; istniejący kontrakt dopuszcza taki webhook, ponieważ zweryfikowany PayPal order ID jest unikalnie przypięty do payment request, a settlement dodatkowo sprawdza kwotę i walutę.
- Utwardzono walidację referencji, gdy PayPal je przekazuje: UUID musi mieć poprawny format, a jednoczesne `custom_id` i `invoice_id` muszą być zgodne. Brak obu pól pozostaje obsługiwany zgodnie z kontraktem dostawcy.
- Dodano regresje dla błędnych i sprzecznych referencji, poprawnego fallbacku `invoice_id` i zachowania ścieżki bez opcjonalnej referencji.
- Odbiór wymaga pełnego CI na dokładnym SHA. Nie wykonano zewnętrznego PayPal E2E, transakcji ani aktywacji Live.


## 2026-12-27 — Korekta kompatybilności webhooka i idempotencji capture

- CI dla commita `8089261` wykryło trzy błędy testów parsera PayPal: wcześniejsze testy kontraktowe celowo dopuszczały brak opcjonalnego `custom_id`, ponieważ settlement koreluje wtedy po zweryfikowanym PayPal order ID i kwocie. Nie był to błąd składni ani kompilacji.
- Przywrócono tę kompatybilność. Jeśli `custom_id` lub `invoice_id` są przekazane, ich format jest walidowany, a jednoczesne wartości muszą być zgodne.
- Dodatkowy audyt settlement wykazał, że po wcześniejszym rozliczeniu drugi, inny capture ID był bezwarunkowo traktowany jako duplikat. Teraz retry jest duplikatem wyłącznie dla tego samego zapisanego capture ID i kwoty; inny capture jest odrzucany.
- Dodano regresje parsera i test PostgreSQL. Odbiór wymaga pełnego CI na nowym SHA; wyników nie uznaje się przed zakończeniem workflow.


## 2026-12-27 — Korekta duplikatu testu PayPal

- CI dla SHA `5bab77a` wykazało jeden pozostały błąd testu parsera na Ubuntu Python 3.13: w module testowym pozostawała starsza funkcja o tej samej nazwie, która nadpisywała nowy test fallbacku `invoice_id` i nie ustawiała pola w fixture.
- Usunięto zduplikowaną definicję. Osobne testy pokrywają teraz: prawidłowy fallback `invoice_id`, brak obu opcjonalnych referencji oraz odrzucanie wartości błędnych/sprzecznych.
- Nie zmieniono logiki produkcyjnej w tej korekcie. Wymagane ponowne pełne CI dla nowego HEAD.


## 2026-12-27 — Idempotencja lokalnego ledgeru płatności

- Audyt `PaymentControlStore.record_signed_payment_event` wykazał, że ponowne użycie istniejącego provider event ID lub payment ID było bezwarunkowo traktowane jako duplikat, bez porównania zamówienia, kwoty i waluty.
- Zmieniono zachowanie: duplikat jest akceptowany tylko przy zgodnej tożsamości płatności, order ID, kwocie i walucie. Konflikt identyfikatora kończy się kontrolowanym `PaymentControlError`.
- Dodano regresje dla ponownego użycia event ID i payment ID z innymi danymi. Wymagane pełne CI na dokładnym SHA.


## 2026-12-27 — Stripe legacy settlement replay integrity

- Audyt równoległej ścieżki Stripe legacy ujawnił, że po statusie `succeeded` każda kolejna zweryfikowana sesja dla tego samego payment request była zwracana jako duplikat bez porównania zapisanego PaymentIntent.
- Zmieniono warunek duplikatu: porównywane są zapisane Checkout Session ID, PaymentIntent ID, kwota i waluta. Konflikt jest odrzucany kontrolowanym błędem.
- Dodano regresję PostgreSQL dla ponownego użycia payment request z innym PaymentIntent. Wymagane pełne CI dla nowego SHA.


## 2026-12-27 — URL parser boundary validation

- W strumieniu Security/Browser wykryto, że `SecurityPolicy.validate_url` odczytywał `parsed.port` bez obsługi `ValueError` dla błędnego portu lub IPv6. Dodano kontrolowaną walidację authority i IDNA.
- W strumieniu Payments analogiczny przypadek występował przy zapisie URL zatwierdzenia PayPal. Dodano kontrolowany błąd i testy dla hosta zewnętrznego, portu 444, niepoprawnego portu i user-info.
- Weryfikacja wymaga pełnego CI dla nowego SHA. Nie wykonano żadnych połączeń płatniczych ani transakcji.


## 2026-12-27 — Cloud login KDF bounds and account-enumeration resistance

- Audyt auth wykazał, że `password_verify` uruchamiał PBKDF2 dla dowolnie długiego tekstu z ograniczonego, ale nadal dużego body JSON. Dodano ten sam zakres 12–256 znaków co przy rejestracji, przed kosztownym KDF.
- Login dla nieistniejącego konta pomijał PBKDF2, co tworzyło różnicę czasową względem istniejącego konta. Dodano stały, niebędący sekretem dummy hash i wykonywanie weryfikacji również dla nieznanych adresów; odpowiedź HTTP pozostaje identyczna.
- Dodano testy limitu wejścia i użycia dummy hash. Pełne CI na dokładnym SHA jest wymagane.


## 2026-12-27 — 18-strumieniowy cykl realizacji

- Dodano `docs/WORKSTREAMS_18.md`: 18 strumieni × 3 podetapy = 54 śledzone zadania.
- Wstępne mapowanie kodu/testów wykonano dla wszystkich 18 obszarów. Implementacje rozpoczęto w strumieniach 01, 02, 04, 09, 16 i 17.
- Nie oznaczono żadnego strumienia jako ukończonego bez trzeciego podetapu (integracja, dokumentacja i CI). Aktualny stan CI należy sprawdzić dla dokładnego HEAD.


## 2026-12-27 — Ochrona baz execution gate, audit i workspace

- Rozszerzono kontrolę symlinków na trzy krytyczne magazyny: ExecutionGate (fail-closed `gate_unavailable`), AuditLog i WorkspaceStore.
- Wspólny test parametryczny obejmuje teraz dziewięć konstruktorów SQLite: finanse, płatności, treasury, analytics, scheduler, task store, execution gate, audit log i workspace store.
- Nadal jest to ochrona przed bezpośrednim symlinkiem pliku bazy, nie pełna obrona przed wyścigiem w katalogu nadrzędnym.


## 2026-12-27 — Korekta walidacji końcowej kropki DNS

- Przegląd nowej regresji wykazał, że wcześniejsze `rstrip(".")` usuwało również wielokrotne końcowe kropki, zanim nowa kontrola mogła je wykryć.
- Zmieniono normalizację: dopuszczona jest pojedyncza końcowa kropka FQDN; dwie lub więcej są odrzucane przed IDNA. Test `example.com..` pozostaje regresją.
- Wymagane CI na aktualnym SHA.


## 2026-12-27 — Rozszerzenie ochrony SQLite i wspólna walidacja DNS

- Audyt wszystkich wywołań SQLite wykazał siedem dodatkowych lokalnych magazynów bez odrzucania bezpośredniego symlinka: BudgetLedger, OrderNotificationStore, OutreachManager, ProjectStore, ProposalManager, OrderStore i BusinessPipeline. Dodano sprawdzenie przed `Path.resolve()`.
- Test parametryczny obejmuje teraz 18 wejść persystencji SQLite (w tym wcześniej chronione EventBus i AgentRunStore). Nadal nie jest to gwarancja ochrony przed równoległą podmianą katalogu nadrzędnego.
- Ujednolicono DNS w publicznym origin Cloud, SecurityPolicy i walidatorze linków statycznego HTML: odrzucanie pustych/niepoprawnych etykiet, podkreśleń, myślników na brzegach, numerycznego TLD oraz wielokrotnych końcowych kropek.
- Dodano regresje dla hostów/origin i wszystkich nowych magazynów. Zmiany oczekują na pełne CI dokładnego SHA.


## 2026-12-27 — Ochrona endpointu zdalnego modelu

- Audyt `ModelConfig` wykazał, że wymagano HTTPS, ale nadal dopuszczano prywatne IP, localhost, lokalne suffixy DNS i niestandardowe porty. Ponieważ klient dołącza klucz API w nagłówku Authorization, błędna konfiguracja mogła skierować sekret do lokalnego lub niezamierzonego endpointu.
- Dodano walidację globalnie routowalnych adresów IP, etykiet DNS, suffixów lokalnych, portu 443 i końcowych kropek. Klient HTTP nadal nie podąża za redirectami.
- Dodano regresje dla prywatnych IPv4/IPv6, link-local, localhost, malformed DNS i portów niestandardowych. DNS resolution/rebinding nadal wymaga ochrony egress po stronie hostingu.
- Zmiana oczekuje na pełne CI dokładnego SHA.


## 2026-12-27 — Ujednolicenie CTA statycznych stron i aliasów localdomain

- Wykryto rozbieżność: walidator CTA v2 i końcowy inspektor HTML odrzucały część prywatnych hostów, ale starszy `BusinessPipeline.build_static_site` dopuszczał dowolny host HTTPS, a oba generatory normalizowały wiele końcowych kropek.
- Ujednolicono walidację CTA obu generatorów z kontrolą końcowego HTML: publiczny DNS lub globalny IP, HTTPS/443, poprawne etykiety, brak lokalnych suffixów, w tym `localhost.localdomain` i `.localdomain`.
- Rozszerzono testy generatorów, Cloud origin, model endpoint i QA HTML. Zmiany oczekują na pełne CI dokładnego SHA.


## 2026-12-27 — Walidacja URL powrotu PayPal/Stripe

- Audyt adapterów wykazał, że walidacja URL powrotu wymagała tylko prefiksu HTTPS (Stripe) lub schematu/hosta (PayPal), dopuszczając m.in. porty niestandardowe i lokalne hosty.
- Dodano wspólny helper `security.public_url.is_public_https_url` i podłączono go do obu adapterów. Walidacja obejmuje host publiczny, port 443, brak credentials/fragmentu oraz blokadę lokalnych/private IP i suffixów.
- Dodano testy helpera oraz testy obu adapterów potwierdzające odrzucanie niebezpiecznych URL przed wywołaniem sieci.
- Nowy SHA wymaga pełnego CI.


## Payment return URL hardening — awaiting CI

- Stripe and PayPal now reject local/private/malformed return destinations before provider network calls using a shared security helper.
- The helper deliberately does not resolve DNS; network egress policy remains a separate production control.
- Added unit and gateway regression tests; exact-commit CI is required before marking this workstream complete.


## Browser allowlist local-host hardening — awaiting CI

- SecurityPolicy now blocks local/special-use DNS suffixes at both allowlist construction and URL validation; an explicit local suffix allowlist cannot bypass the restriction.
- Regression tests cover localhost.localdomain, .local, .internal, .lan and .home.arpa.


## Payment API redirect hardening — awaiting CI

- Stripe no longer follows redirects automatically; Stripe and PayPal verify final API response host, TLS scheme, port, credentials and fragment before accepting a response.
- Added regression tests with hostile final response URLs.


## Rate limiter key-flood CPU bound — awaiting CI

- Full-table global purges are throttled to at most once per `min(1 second, window)`; new keys remain denied while the table is full and cleanup is deferred.
- Added deterministic tests for bounded purge frequency and recovery after expiry.


## 2026-12-27 — Walidacja URL płatności PayPal/Stripe
- Dodano wspólny moduł `security.public_url` do walidacji publicznych adresów HTTPS dla checkout return/cancel.
- Walidacja odrzuca loopback/private/link-local IP, lokalne suffixy DNS (w tym `.localdomain`), malformed DNS, credentials, niestandardowe porty, fragmenty i zbyt długie wartości.
- Tą samą kontrolą objęto linki checkout/approval zwracane przez providerów przed udostępnieniem ich wywołującym.
- Dodano testy jednostkowe i regresje obu adapterów. Pełne CI dokładnego SHA oczekuje; nie deklarować PASS przed zakończeniem workflow.


## 2026-12-27 — Fencing token dla Cloud workerów
- Każde przejęcie zadania Cloud otrzymuje nowy losowy token zapisany w istniejącym polu `lease_owner`; zakończenie i błąd wymagają tokenu konkretnego przejęcia, a nie stałego identyfikatora procesu.
- Worker przekazuje token zwrócony wraz z zadaniem. Dodano regresję PostgreSQL: ten sam worker ponownie przejmuje wygasłe zadanie, stary token jest odrzucany, nowy może zakończyć zadanie.
- Bez migracji schematu. Wynik integracji PostgreSQL i pełne CI dla nowego SHA oczekują.


## 2026-12-27 — Utwardzenie granicy nawigacji Browser
- SecurityPolicy odrzuca teraz whitespace, znaki sterujące/DEL i backslash przed parsowaniem URL; zachowuje HTTPS, brak credentials/query/fragmentów, port 443, public DNS i allowlist.
- Dodano regresje na backslash host-confusion, whitespace w ścieżce, DEL i błędne suffixy hosta. Pełne CI nowego SHA oczekuje.

- Dodatkowo odrzucono jednoliterowe suffixy DNS oraz nieprawidłowe typy/wartości limitu długości we wspólnym walidatorze URL.


## 2026-12-27 — Fencing token trwałej orkiestracji agentów
- Każdy run orkiestracji otrzymuje niejawny token dzierżawy; heartbeat, checkpointy kroków, zakończenie i błąd wymagają aktualnego tokenu oraz niewygasłej dzierżawy.
- Resume atomowo rotuje token, blokując staremu procesowi odnowienie, zapis checkpointu, zakończenie lub oznaczenie wznowionego runu jako failed. Dodano migrację SQLite bez resetu danych.
- Dodano regresję stale-worker po resume. Pełne CI dokładnego SHA oczekuje.


## 2026-12-27 — Zweryfikowany checkpoint bezpieczeństwa i orkiestracji

- Kodowy SHA: `afe7a9e303c7ea418bf5a1f43fe82d5d9f37b5a3` na `work/pc-first-no-model`.
- Astra tests run `52188418962`: PASS; Linux/Windows Python 3.12 i 3.13, Cloud/PostgreSQL integration oraz generowanie/weryfikacja demo Product Factory PASS. Linux Python 3.12 i 3.13: po `1348 passed, 20 skipped`.
- macOS compatibility run `52188411110`: PASS dla Python 3.12 i 3.13.
- Windows installer run `52188411154`: PASS; build, executable/installer smoke test i kontrola bezpieczeństwa uninstall PASS.
- Dependency audit: brak znanych podatności w audytowanych zależnościach; własny pakiet `astra-ai` pominięty, ponieważ nie istnieje w PyPI.
- Zweryfikowane bloki: publiczne URL płatności PayPal/Stripe i linki providerów; fencing tokenów Cloud workerów; fencing trwałych runów agentów i migracja SQLite; granica parsera URL Browser; walidacja CTA statycznych stron.
- Ten checkpoint potwierdza CI, nie gotowość produkcyjną. Nadal wymagane są ręczny odbiór na PC, drill backup/restore/rollback, niezależny audyt bezpieczeństwa, formalności prawne/prywatnościowe i zatwierdzenie konfiguracji usług.


## 2026-12-28 — Audyt postępu i gotowości na dokładnym HEAD

- Audytowany HEAD: `9ed3d46416229978321433375abc48a82fee1e75`; pełny raport: `docs/AUDIT_2026-12-28.md`.
- Tracker 18 × 3: 29/54 podetapów ukończonych, 2 częściowe, 23 otwarte. Ważony postęp jawnie śledzonego zakresu: 55,6% = (29 + 0,5 × 2) / 54. Nie jest to procent linii kodu.
- Katalog modułów: 14 obszarów; 1 ready_local (7,1%), 12 partial, 1 disabled. Gotowość do publicznego uruchomienia pozostaje NOT READY.
- Git tree: 350 plików, 2 286 670 bajtów, 266 plików Python, 88 plików testowych Python. Zidentyfikowano 65 pustych nie-testowych plików Python (bez __init__.py); wymagają przeglądu import graph i decyzji, czy są placeholderami.
- CI dokładnego HEAD: Astra tests PASS; macOS compatibility PASS; Windows installer PASS. Linux 3.12/3.13: po 1348 passed, 20 skipped; Windows 3.12/3.13: po 1326 passed, 42 skipped; macOS 3.12/3.13: po 1343 passed, 25 skipped. Cloud/PostgreSQL integration, package smoke, demo Product Factory i pip-audit PASS.
- pip-audit nie zgłosił znanych podatności audytowanych zależności; lokalny pakiet astra-ai 0.2.0 pominięto, ponieważ nie istnieje w PyPI.
- Otwarte bramki: ręczny odbiór PC/UI, backup/restore/rollback drill, pełne testy adversarial sandbox i tenant isolation, Cloud/browser E2E i monitoring, niezależny audyt bezpieczeństwa, formalności prawne/prywatnościowe oraz zewnętrzny PayPal Sandbox E2E. Brak wdrożenia produkcyjnego i płatności Live.
- Audyt był odczytowy; master niezmieniony, PR #4 otwarty i niescalony.


## 2026-12-28 — Dodatkowa lokalna weryfikacja artefaktu źródłowego
- Pobrany sanitizowany artefakt dla SHA `9ed3d46416229978321433375abc48a82fee1e75`; lokalny Python 3.13.5: `pytest` 1348 passed, 20 skipped, 0 failed.
- `compileall`, `scripts/check_module_catalog.py` oraz `node --check` dla obu plików JS — PASS.
- AST: 30 343 linie Python, 26 295 niepustych; 65 pustych nie-testowych plików Python poza `__init__.py`, bez bezpośrednich importów wykrytych przez AST; wymagają przeglądu dynamicznego użycia.
- Szczegóły: `docs/AUDIT_2026-12-28.md`.



## 2026-12-28 — Blok realizacji 18 strumieni A

- Kodowy commit: `c57edc51e5bbd18184ec8f465f27faab6aee9142` na `work/pc-first-no-model`.
- `security.secrets`: redakcja nakładających się wartości działa od najdłuższej wartości; odrzucono przekazanie pojedynczego stringa zamiast kolekcji sekretów.
- PayPal, Stripe i Cloud webhooki pobierają sekrety przez EnvironmentSecretProvider; nieprawidłowe znaki sterujące powodują fail-closed przed żądaniem sieciowym.
- Testy pełne lokalnie: 1 354 passed, 20 skipped. Testy zakresowe: 246 passed, 19 skipped.
- Drill backup/restore: SQLite i workspace ZIP odtworzone w czystym katalogu tymczasowym; odczyt danych po restore zgodny. Pomiar lokalny: backup SQLite 0,002453 s, restore 0,003590 s (mała baza 8 KiB); nie jest to produkcyjne RPO/RTO.
- Astra tests, macOS compatibility i Windows installer dla nowego SHA uruchomione, lecz przy ostatnim odczycie nadal in progress/pending. Cloud/PostgreSQL testy lokalne skipped z powodu braku DATABASE_URL.
- Brak merge, deployu, aktywacji płatności Live lub transakcji.



## 2026-12-28 — Izolacja tenantów i granice Cloud

- Dodano PostgreSQL regresję izolacji odczytu PayPal capture request: właściciel zamówienia widzi własne żądanie, inny tenant otrzymuje brak wyniku; drugi tenant nie widzi zamówienia na liście.
- Test został dodany do `tests/test_cloud_postgres.py`; lokalnie pominięty, ponieważ brak `DATABASE_URL`. Wymagany odbiór przez Cloud/PostgreSQL CI dla SHA `8b178d30223126e7f4b851faea2c3724d7711ba2`.
- Audyt wykazał, że rate limitery Cloud są pamięciowe i per-process; nie zapewniają wspólnego budżetu przy wielu instancjach.
- Dodano podstawowe API wiadomości dla zamówień: GET/POST, kontrola właściciela i tenanta, admin access, CSRF, rate limit, limit 4 000 znaków i 100 wiadomości na odczyt. Lokalny test tras PASS; PostgreSQL cross-tenant E2E oczekuje na CI. Brak jeszcze UI desktop/web i powiadomień.



## 2026-12-28 — Orkiestracja specjalistów i końcowy lokalny zestaw

- Dodano test współbieżnego wykonania dwóch niezależnych specjalistów z barierą synchronizacyjną oraz test odrzucenia agenta ogólnego w trybie parallel.
- Audyt potwierdził limit 3 ról, preflight, brak narzędzi dla równoległych specjalistów, limity wejścia/wyjścia i heartbeat trwałej orkiestracji.
- Pełny lokalny zestaw po zmianach: 1 358 passed, 22 skipped; compileall, katalog modułów i oba node --check PASS.
- Aktualny kodowy commit: 32975b0aebf4ebc0cbeeb161934829ac9f43c718; Astra tests, macOS compatibility i Windows installer uruchomione/oczekujące na wynik. Cloud/PostgreSQL testy są częścią CI, lokalnie skipped bez DATABASE_URL.
- Otwarta luka orkiestracji: brak bezpiecznego anulowania już uruchomionego wątku Pythona, timeoutów per rola i budżetów per rola; nie deklarować tej funkcji jako gotowej.



## 2026-12-28 — Współdzielony rate limiting Cloud

- Dodano tabelę `cloud_rate_limits` oraz atomowy fixed-window upsert PostgreSQL, współdzielony między instancjami Cloud.
- Limity są oddzielne dla IP logowania, konta i IP publicznego leadu. Do bazy trafiają wyłącznie SHA-256 identyfikatorów, nie surowe e-maile/IP.
- Lokalny limiter sliding-window z limitem kluczy pozostaje dodatkową warstwą ochrony pamięci; awaria PostgreSQL powoduje fail-closed. Przy każdym przyjęciu usuwane jest maksymalnie 50 nieaktywnych wpisów starszych niż 24 h.
- Dodano test dwóch niezależnych instancji CloudStore, które współdzielą budżet. Test PostgreSQL lokalnie skipped bez DATABASE_URL i czeka na CI.
- Pełny lokalny zestaw: 1 362 passed, 23 skipped; compileall, katalog modułów i JavaScript syntax PASS.
- Kodowy SHA: 0f0c3f830db5498d7f8f08904e82d8f7840e16f7; Astra tests, macOS i Windows installer oczekują na wynik CI.



## 2026-12-28 — Blok testów sesji, API i finansów

- Cloud API: parser JSON odrzuca powtórzone klucze na każdym poziomie; testy obejmują również pełną rotację sesji/CSRF i logout z unieważnieniem pojedynczej sesji.
- Treasury: dodano test współbieżnej alokacji z dwóch instancji i test zachowania dokładnej sumy groszy przy wielu rozkładach udziałów.
- Pełny zestaw lokalny: 1 367 passed, 23 skipped, 0 failed; compileall, module catalog i JavaScript syntax PASS.
- Kodowy SHA: 608e2e02bb8d11fa34dc3b6ebecc379cb2fcaa4d. Linux 3.12/3.13 i Cloud/PostgreSQL CI PASS; Windows i macOS nadal oczekują w ostatnim odczycie.
- Workflow release: publikacja jest wyłącznie ręczna po `workflow_dispatch` z `confirm_publish=true`; tag push uruchamia weryfikację, ale nie publikuje. Nie uruchomiono release.



## 2026-12-28 — Dodatkowe regresje i aktualny odbiór

- Dodano PostgreSQL test wygaśnięcia/revocation sesji i test odnowienia wspólnego rate limit window.
- Dodano regresję orkiestracji równoległej: po błędzie jednej roli pozostała rola kończy pracę przed zwróceniem błędu; manager zwalnia blokadę i może przyjąć kolejne zadanie.
- Pełny lokalny zestaw: 1 368 passed, 25 skipped, 0 failed; compileall, module catalog i JavaScript syntax PASS.
- Kodowy SHA: 5536a7a31226fa59f48225a6ea7de407b9fbaafd. Windows Installer in progress, Astra matrix i macOS pending w ostatnim odczycie. Brak lokalnego DATABASE_URL powoduje skip testów PostgreSQL.
- Nieukończone bramki: realne PostgreSQL CI na najnowszym SHA, OS-level sandbox, bezpieczne anulowanie workerów, owner-PC acceptance, pomiar RPO/RTO i dane prawno-prywatnościowe właściciela.


## 2026-12-28 — Naprawa regresji PostgreSQL UUID w teście sesji
- Odczyt logów GitHub Actions dla HEAD `d7870c7300df3bda9647bbcb7ccbd5844213e64d` wykazał jedną awarię w `test_postgres_session_expiry_and_revocation_are_enforced`: psycopg zwraca kolumnę UUID jako `uuid.UUID`, natomiast `register()` udostępnia identyfikator jako tekst. Kod produkcyjny działał poprawnie; niezgodność dotyczyła porównania w teście.
- Poprawiono asercję na porównanie znormalizowanych wartości `str(row["id"]) == str(user["id"])`; nie osłabiono kontroli tożsamości ani logiki sesji.
- Commit poprawki testu: `77087ae21393619555cb23481f3071d322bc66fb`.
- Windows installer workflow dla poprzedniego HEAD przeszedł w całości; Linux/Windows matrix Python 3.12/3.13 i pełny lokalny test job PASS. Cloud/PostgreSQL miał 16 passed i 1 failed z powodu wskazanego typu UUID. MacOS run nie zwrócił jeszcze jobów.
- Wymagane: ponowne pełne Astra tests, Cloud/PostgreSQL, macOS compatibility i Windows installer dla jednego końcowego SHA. Do czasu tych wyników nie zwiększać wskaźnika postępu ani nie deklarować finalnego CI PASS.
- Pozostałe bramki: owner-PC acceptance, realny backup/restore i RPO/RTO, OS-level sandbox, bezpieczna anulacja workerów, dane prawno-prywatnościowe właściciela. Public customer-data readiness pozostaje NOT READY.


## 2026-12-28 — Odbiór właścicielski i bieżące CI
- Dodano `docs/OWNER_ACCEPTANCE.md`: konkretna checklista odbioru PC, lokalnego SQLite backup/restore, PostgreSQL backup/restore w odrębnej bazie testowej, sandboxa oraz danych prawno-prywatnościowych. Zawiera bezpieczne granice: żadnego restore na produkcji, żadnych sekretów w repo/czacie.
- Naprawa testu UUID została zweryfikowana przez Cloud/PostgreSQL CI dla SHA `6c6b98fc53f43fafe11c99e831fcf66c7a170402`: job `cloud-integration` PASS; Linux Python 3.12/3.13 PASS. Windows Python 3.12/3.13 oraz instalator były w toku w ostatnim odczycie; macOS workflow pozostawał w kolejce.
- Nowy HEAD dokumentacyjny: `64ac66c1ab6c2a7724562ace3cd9308de4e22ce4`; CI dla tego dokładnego SHA zostało uruchomione i oczekuje. Nie przenosić wyników poprzedniego SHA na nowy commit.
- Nie zwiększono wskaźnika realizacji: odbiór PC, zmierzone RPO/RTO, OS-level sandbox i dane operatora wymagają rzeczywistej czynności właściciela. Public customer-data readiness pozostaje NOT READY.


## 2026-12-28 — Final audit checkpoint d8b0059 / documentation sync
- Audyt: `docs/FINAL_AUDIT_2026-12-28.md`.
- Na źródłach pobranych z checkpointu d8b005927d9ccddfde95a0e4548135baaddec772: 1 368 passed, 25 skipped, 0 failed; compileall, module catalog, JS syntax i shell syntax PASS.
- Astra tests run 52317281720 PASS; Windows installer run 52317281671 PASS; macOS 3.13 PASS, macOS 3.12 nadal QUEUED (job 161959415107). Nie oznaczać całego macOS workflow jako PASS.
- Tracker: 36 ukończonych, 17 częściowych, 1 otwarty (82,4% ważonego trackera); nie jest to gotowość produkcyjna.
- Public customer-data readiness: NOT READY. Owner-PC acceptance, real restore/RPO/RTO, OS sandbox, subprocess cancellation, TOCTOU hardening i legal/privacy inputs pozostają otwarte.
- Dokumentacyjny checkpoint: `bcba5d28f4ba32cc856d262906e92a9e5341dc9f` (gałąź `work/pc-first-no-model`). Nie zmieniano master, PR #4 nie scalono, brak deploy/release/live payments.


## 2026-12-28 — Ponowny odbiór CI dla checkpointu dokumentacyjnego ebbb9d7
- Dokładny HEAD: `ebbb9d7bf035eb371dcf8bfc751ee049d98e7311` na `work/pc-first-no-model`.
- Astra tests run `52363676009`: completed/success. Linux i Windows, Python 3.12/3.13, Cloud/PostgreSQL integration, build/smoke pakietów, dependency audit, source bundle i demo package — PASS.
- Windows installer run `52363675980`: completed/success; verify, build, smoke-test instalacji i deinstalacji — PASS.
- macOS compatibility run `52363676003`: Python 3.12 PASS; Python 3.13 pozostaje QUEUED. Cały workflow macOS nie jest jeszcze PASS.
- PR #4 nadal open/unmerged; `master` pozostaje bez zmian. Nie wykonano deploy/release/płatności.
- Ważony tracker pozostaje 82,4% (36 done, 17 partial, 1 open); wynik nie rośnie od samego ponowienia CI. Public customer-data readiness: NOT READY.
- Nadal wymagają rzeczywistego odbioru: PC właściciela, backup/restore i RPO/RTO, OS sandbox, subprocess cancellation, TOCTOU hardening oraz dane/polityki prawne i prywatnościowe właściciela.


## 2026-12-28 — Zabezpieczenie czasu odpowiedzi zdalnego modelu
- Dodano monotoniczny limit 90 s dla strumieniowania body odpowiedzi modelu oraz krótkie timeouty I/O HTTP (5 s, connect 10 s). Chroni to przed nieskończonym podtrzymywaniem strumienia przez dostawcę, który stale wysyła małe fragmenty.
- Dodano test regresyjny przekroczenia limitu i izolowany zegar testowy.
- Granica: deadline obejmuje iterację body; nagłówki są ograniczane timeoutem bezczynności HTTPX. To nie jest natychmiastowe anulowanie aktywnego żądania ani zastępstwo dla izolowanego subprocess/worker.
- Weryfikacja: na wcześniejszym SHA `cd9f47b` Ubuntu Python 3.12/3.13 i Cloud/PostgreSQL zakończyły się PASS; Windows był jeszcze in progress. Dla dokładnego HEAD `6dfc8f428238df03ee1f8e5f80deba4f1130b9ee` nowe workflow push/PR zostały uruchomione, ale w ostatnim odczycie pozostają pending/queued bez jobów. Nie uznawać zmiany za zaliczoną do czasu CI dla dokładnego SHA.
- Tracker pozostaje 82,4%; nie zwiększono go na podstawie samego kodu. Pozostałe OS sandbox, przerwanie aktywnych wywołań, TOCTOU, odbiór właścicielski i legal/privacy pozostają otwarte.


## 2026-12-28 — Weryfikacja CI dokładnego HEAD 5cdac02
- Potwierdzony HEAD gałęzi `work/pc-first-no-model`: `5cdac0260a8e3a48e0a6f9e58a0dd8075ffda052`.
- Astra tests: run `52369392324` — completed/success; Linux i Windows Python 3.12/3.13, Cloud/PostgreSQL integration, source bundle oraz demo package — PASS.
- Windows installer: run `52369392311` — completed/success; verify, build i smoke-test — PASS.
- macOS compatibility: run `52369392341` zakończony jako failure, ponieważ job Python 3.12 został anulowany; Python 3.13 PASS. Dodatkowy PR run `52369386311` ma oba joby anulowane. Próba ponownego uruchomienia anulowanych jobów zwróciła HTTP 403, ponieważ GitHub raportował, że workflow run jest już uruchomiony. Nie oznaczać macOS jako PASS.
- Wniosek: główne testy, Cloud/PostgreSQL i instalator są zielone na dokładnym HEAD; pełny zestaw platformowy nie jest zielony z powodu anulowanego macOS. Wymaga ręcznego wznowienia workflow z GitHub Actions lub usunięcia blokady runu.
- Ważony tracker pozostaje 82,4% (36 ukończonych, 17 częściowych, 1 otwarty); samo CI nie zamyka podetapów ani bramek właścicielskich.
- Nadal otwarte: hard cancellation i per-role budgets dla agentów, twarda izolacja OS/sieci/zasobów na Windows/macOS, filesystem TOCTOU hardening, odbiór na PC właściciela, rzeczywisty restore/RPO/RTO, legal/privacy owner input oraz decyzja o release/deploy.
- PR #4 pozostaje otwarty i niescalony; master bez zmian; brak deploy/release/aktywacji płatności.


## Korekta wyniku macOS — dokładny kod 5cdac02
- Ponowny odczyt źródłowego runu `52369392341` i jego jobów wykazał, że wcześniejszy raport opierał się na nieaktualnym stanie próby 1. Run zakończył się `completed/success` w próbie 2.
- macOS Python 3.12: job `162003554151` — PASS.
- macOS Python 3.13: job `162003556467` — PASS.
- Oba joby wykonały kompilację, walidację skryptów instalatora, kontrolę składni JavaScript, pełny pytest, build/smoke pakietów oraz pip-audit.
- Wniosek: wszystkie trzy główne workflow na kodowym SHA `5cdac0260a8e3a48e0a6f9e58a0dd8075ffda052` są zielone: Astra tests `52369392324`, Windows installer `52369392311`, macOS `52369392341`.
- Dokumentacyjny HEAD po zapisaniu korekty nie zmienia kodu. Nie oznacza to zamknięcia bramek właścicielskich ani produkcyjnej gotowości.


## Tracker update — 2026-12-28 (after exact-SHA CI)
- Pierwotny tracker 18 × 3 został przeliczony po pełnym zielonym CI dla kodowego SHA `5cdac0260a8e3a48e0a6f9e58a0dd8075ffda052`: Astra tests, Cloud/PostgreSQL, Windows installer i macOS Python 3.12/3.13 PASS.
- Aktualny wynik: **46/54 ukończone, 8/54 częściowe, 0/54 otwartych = 92,6% ważonego trackera**. Metoda: `(46 + 0.5 × 8) / 54`.
- Jest to postęp pierwotnego trackera, nie produkcyjna gotowość. Nadal obowiązuje `NOT READY FOR PUBLIC CUSTOMER DATA`.
- Pozostałe bramki: Cloud desktop UI/powiadomienia, odbiór logów na realnym hostingu, ogólny FileManager TOCTOU, właścicielski backup/restore i RPO/RTO, hard cancellation/per-role budgets, OS sandbox dla niezaufanego kodu, ręczny odbiór PC, legal/privacy inputs oraz świadoma decyzja o release/deploy.
- Dokumentacyjny HEAD po aktualizacji trackera nie zmienia kodu. PR #4 pozostaje open/unmerged; master bez zmian; brak deploymentu, release i aktywacji płatności.


## Tracker correction — 2026-12-28

- Podetap 18.3 zmieniono z otwartego na częściowy: pełne CI jest już zielone na dokładnym kodowym SHA `5cdac0260a8e3a48e0a6f9e58a0dd8075ffda052`; ręczny odbiór właścicielski, backup/restore, rollback i decyzje release pozostają niezaliczone.
- Podetap 06.3 pozostaje częściowy wyłącznie z powodu braku odbioru logów na rzeczywistym hostingu; wynik CI nie zastępuje tej próby.
- Zweryfikowany licznik pierwotnego trackera 18 × 3: 46 ukończonych, 8 częściowych, 0 otwartych = 92,6% ważonego postępu. To nie jest procent gotowości produkcyjnej; status pozostaje `NOT READY FOR PUBLIC CUSTOMER DATA`.


## 2026-12-28 — Migracja do 18 pełnych etapów
- Wprowadzono nowy tracker 18 kompletnych etapów w `docs/WORKSTREAMS_18.md`; dawny tracker 54 podetapów zachowano bez zmian w `docs/WORKSTREAMS_18_ARCHIVE_54.md`.
- Nowy tracker rozdziela status implementacji od testów i odbiorów zewnętrznych. Nie wyliczono nowego procentu, ponieważ brak zatwierdzonego modelu wag dla 18 zakresów o różnej wielkości.
- Wstępny audyt katalogu modułów nadal wskazuje 1 moduł `ready_local`, 12 `partial` i 1 `disabled`. Publiczne dane klientów pozostają NOT READY.
- Wszystkie 18 etapów zostały sklasyfikowane; żaden nie jest COMPLETE. Etap 17 ma status TESTED wyłącznie w granicach udokumentowanego CI dla kodowego SHA `5cdac0260a8e3a48e0a6f9e58a0dd8075ffda052`.
- PR #4 pozostaje otwarty i niescalony; master bez zmian; brak deploy/release/płatności. Kolejny krok: ponownie pobrać dokładny branch HEAD, odczytać wszystkie workflow dla kodu i kontynuować implementację braków poza dokumentacją.


## 2026-12-28 — Astra Cloud messaging UI integration
- Dodano w kliencie `api/cloud_client.py` uwierzytelnione pobieranie i wysyłanie wiadomości do wątku zamówienia; walidacja UUID, treści 1–4000 znaków, CSRF, mapowanie błędów 401/403/404/429 i walidacja odpowiedzi.
- Dodano w desktopowej zakładce Astra Cloud listę wątku, ręczne odświeżanie i wysyłanie po jawnym kliknięciu; wylogowanie czyści treść i pole wiadomości. Brak automatycznego outreachu.
- Dodano `tests/test_cloud_client.py` z testami ścieżek sukcesu, CSRF, błędnych danych, niedostępnego zamówienia, rate limit i niepoprawnej odpowiedzi.
- Zaktualizowano architekturę i tracker etapów 8/9. Nie zaliczono ich jako TESTED przed CI na dokładnym SHA. Nadal brak UI wiadomości po stronie przeglądarki klienta i kanałów powiadomień.
- Kodowy checkpoint do weryfikacji CI: `14b37463a3caa5065d55645fd6aa8a86a4dc0e48`; workflow Astra tests, macOS i Windows installer zostały uruchomione i oczekują.


## 2026-12-28 — Cloud messaging completion pass
- Klient `api/cloud_client.py`: dodano pobieranie i wysyłanie wiadomości z walidacją UUID, treści, CSRF, statusów błędów oraz koperty JSON. Odrzucany jest rzeczywisty znak NUL.
- Desktop `apps/desktop/main.py`: zakładka Astra Cloud pokazuje przewijany wątek wybranego zamówienia, umożliwia ręczne odświeżenie i wysłanie wiadomości. Wylogowanie czyści widok. Nie ma automatycznego outreachu.
- Backend `api/cloud.py`: pobiera najnowsze 100 wiadomości przez DESC LIMIT 100 i odwraca wynik do chronologicznego renderowania. Test PostgreSQL sprawdza okno 100/105 wiadomości i kolejność.
- Dodano `tests/test_cloud_client.py` (walidacja, CSRF, błędy HTTP, malformed JSON) i jawny krok focused testów w workflow.
- Kodowy checkpoint: `8402b927258f621eb0f6fd6114bcb704951d3121`; workflow dla niego zostały anulowane wskutek kolejnych commitów w trakcie tej samej kolejki. Nie zaliczono zmian jako TESTED. Następny push workflow ma uruchomić całość na skonsolidowanym checkpointcie.
- Nadal brakuje browser UI rozmów, powiadomień i paginacji starszych wiadomości. Ograniczenie: API udostępnia tylko najnowsze 100 wpisów.


## 2026-12-28 — Browser Cloud conversation UI
- Rozszerzono `web/panel.js` i `web/panel.html`: każde zamówienie ma rozwijany wątek, ręczne odświeżanie, historię wiadomości i formularz wysyłania. Renderowanie używa `textContent`, a POST korzysta z istniejącego CSRF tokenu i uwierzytelnionej sesji.
- Desktopowa zakładka Astra Cloud nadal obsługuje wątki, ręczne odświeżanie i wysyłanie; dodałem bezpieczną obsługę błędów transportowych.
- Backend zwraca najnowsze 100 wiadomości chronologicznie; test PostgreSQL sprawdza limit i kolejność.
- Nie zaliczono zmian jako TESTED: brak lokalnego checkoutu/runtime, a kolejne commity w krótkiej serii powodowały anulowanie lub brak przypisanych runów CI. Ostateczny SHA kodu wymaga uruchomienia workflow po stronie GitHub.
- Nadal brak powiadomień push/e-mail, paginacji starszych wiadomości oraz pełnych E2E przeglądarki.


## Integrated checkpoint after Cloud messaging UI work
- Branch checkpoint: `a7c7c06ec750a6cbcac7299aef8394ac33adc842` (includes the latest source, tests, workflow and documentation changes).
- The Cloud messaging feature spans `api/cloud.py`, `api/cloud_client.py`, `apps/desktop/main.py`, `web/panel.js`, and `web/panel.html`; regression coverage includes `tests/test_cloud_client.py`, existing `tests/test_cloud.py` route/CSRF checks, and the new bounded-history test in `tests/test_cloud_postgres.py`.
- GitHub Actions runs created for intermediate code commits were cancelled while subsequent commits were pushed. No successful workflow run is available for the integrated checkpoint. Attempting to retry a cancelled run returned HTTP 403 (workflow run cannot be retried); no local repository checkout/runtime is available in this session. Treat all changes after the green code SHA `5cdac0260a8e3a48e0a6f9e58a0dd8075ffda052` as NOT TESTED until a new push/dispatch from an authorized GitHub actor runs CI on the integrated branch head.
- The current stage tracker therefore keeps stage 17 IN PROGRESS; no new whole-project percentage is claimed. Public customer data remains NOT READY.


## Checkpoint correction — latest Cloud client hardening
- Po poprzednim checkpointcie dodano w `api/cloud_client.py` wczesny limit `len(body) <= 4000` przed `strip()`, aby nie alokować kopii ogromnego wejścia przed odrzuceniem. Najnowszy kodowy commit tej poprawki: `d23c91fa7c4bcbd36971a80e416bc5b43752efdd`.
- Dla tego SHA nie ma przypisanego runu CI. Poprzednie próby CI dla pośrednich commitów były anulowane; nie twierdzimy, że nowa funkcja przeszła testy. Stage 17 pozostaje IN PROGRESS.


## Cloud thread query performance hardening
- Dodano indeks PostgreSQL `cloud_messages_thread_idx(order_id, created_at DESC, id DESC)`, dopasowany do zapytania pobierającego najnowsze 100 wiadomości.
- Dodano test integracyjny sprawdzający obecność indeksu oraz istniejący test okna 100/105 rekordów i chronologicznej kolejności.
- Kodowy commit: `cea755f71801910162bb5012e27e0bebca638a65`. Brak zielonego CI dla aktualnego kodu; etap 17 nadal IN PROGRESS.


## Cloud message abuse-control hardening
- Dodano lokalny limit 120 odczytów wątku na uwierzytelnionego użytkownika/minutę oraz współdzielony limit PostgreSQL `messages_read` między instancjami Cloud. Błąd wspólnego limitera zamyka dostęp (fail closed).
- Dodano test trasy HTTP potwierdzający odpowiedź 429 i brak wywołania odczytu magazynu po przekroczeniu limitu.
- Kodowy checkpoint: `a89eab775909646ce9d83ed9b3fa82e627b7ec4a`; brak potwierdzonego runu CI na aktualnym SHA. Stage 8 i 17 pozostają IN PROGRESS.


## 2026-12-29 — Master completion protocol activated
- Added and adopted `docs/MASTER_AUTONOMOUS_COMPLETION_PROMPT.md` as the execution contract for the full 18-stage project. This is an instruction baseline, not evidence that any stage is complete.
- Repository branch head before this documentation change: `181bdbfa520783fca21b53f889df0584cc43e8f1`; code verification checkpoint remains `a0548c8e747564a1a4e4e8fe6cf81244710ed1a8`.
- Current tracker assessment remains stages 1–17 IN PROGRESS and stage 18 BLOCKED. No aggregate completion percentage is asserted because no defensible weighting model exists.
- Next execution priorities: close high-risk filesystem/sandbox TOCTOU gaps with platform-specific tests; harden supervised execution/cancellation; expand Cloud/API and desktop/browser E2E; complete memory lifecycle and data isolation; add performance and recovery drills. External owner acceptance, legal/privacy inputs, physical-PC verification, and production activation remain owner-gated.
- This commit is documentation/protocol-only; it does not represent feature implementation or test evidence. A push should trigger repository CI; record results against the resulting exact commit SHA.


## 2026-12-29 — Twarda bramka dowodowa statusu COMPLETE
- Zastosowano protokół master do walidatora 18 etapów: `scripts/check_project_stages.py` wymaga teraz dla każdego etapu COMPLETE jawnych dowodów implementacji, integracji, testów, bezpieczeństwa, dokumentacji, 40-znakowego CI SHA i odbioru.
- Dodano testy regresyjne: odrzucenie COMPLETE bez dowodów, akceptacja pełnego zestawu dowodów oraz odrzucenie niepoprawnego SHA.
- Zmiana zabezpiecza przed przypadkowym/fałszywym oznaczeniem etapów jako COMPLETE; nie oznacza ukończenia żadnego etapu. Weryfikacja CI zostanie przypisana do nowego commita po push.


## 2026-12-29 — Process termination identity hardening
- Source baseline: da3f8e4ed58f0e010077c803a4ea01b526cb9db8 on work/pc-first-no-model; the source bundle was obtained from the successful CI run for that exact SHA.
- Hardened tools/managed_computer.py: bounded one-time approval token validation; callback exceptions are sanitized and fail closed; callback acceptance must be exactly True; after approval the target PID is reopened and its creation time, running state, protected-system name and current-user owner are rechecked before graceful termination.
- Added four groups of regression coverage in tests/test_managed_computer.py for invalid tokens, callback exceptions, changed owner and changed protected-process identity. Targeted tests: 30 passed. Full local suite on the modified source tree: 1,409 passed, 27 skipped, 0 failed with -W error::ResourceWarning.
- docs/SECURITY.md records the remaining boundary: termination still uses platform PID APIs and is not a kernel-handle-bound atomic operation; timeout never escalates to forced kill.
- This local verification includes uncommitted changes based on the source bundle; the resulting commit SHA and exact-SHA CI must be recorded before marking the work TESTED. Stages 6, 7 and 17 remain IN PROGRESS; stage 18 remains BLOCKED.


## 2026-12-29 — Windows process termination fail-closed correction
- Audyt semantyki psutil wykazał, że `Process.terminate()` na Windows używa `TerminateProcess` i wymusza zakończenie, wbrew gwarancji menedżera, że nie stosuje force-kill.
- `tools/managed_computer.py` blokuje teraz tę operację na Windows przed lookupem procesu i przed wywołaniem approval callback. Lista i inspekcja procesów pozostają dostępne.
- Dodano test regresyjny. Zmiana wymaga dokładnego CI na nowym SHA; nie deklarować jej jako TESTED przed zakończeniem Windows/macOS/Linux workflow.
- Ponowne włączenie wymaga handle-bound identyfikacji procesu oraz bezpiecznego żądania WM_CLOSE, bez fallbacku do TerminateProcess.


## 2026-12-29 — Code-only completion protocol and progress accounting
- Added `docs/MASTER_CODE_COMPLETION_PROMPT.md` to drive all independently executable implementation, integration, security, testing, performance and documentation work to verified completion.
- The prompt explicitly separates autonomous code completion from owner-dependent acceptance/production gates. No merge, deployment, release, paid activation, live payment or customer outreach is authorized.
- Current active tracker remains stages 1–17 IN PROGRESS and stage 18 BLOCKED. The tracker does not provide a defensible aggregate code percentage. Module catalog snapshot in the latest audit: 1/14 ready_local, 12/14 partial, 1/14 disabled; this is a readiness distribution, not a code-completion percentage.
- Historical 92.6% belongs to the retired 54-substep tracker and must not be presented as current progress.
- Next execution must create a weighted, evidence-backed code requirement register and verify each item on exact commit SHA before computing a percentage. Owner-only tasks must be tracked separately and excluded only when they are genuinely external actions.


## 2026-12-29 — Evidence-based code completion register
- Added `docs/CODE_COMPLETION_REGISTER.md` with the 14-module baseline, documented code gaps, owner-gated exclusions and a method for creating a weighted verified-requirements register.
- Catalog snapshot: 1/14 ready_local, 12/14 partial, 1/14 disabled. The simple 50% index (ready=1, partial=0.5, disabled=0) is only a module-readiness proxy, not the percentage of completed code.
- Exact autonomous code-completion percentage remains unmeasured until each module is decomposed into weighted requirements and verified on exact commit SHAs. Historical 92.6% is retired and must not be reported as current.


## 2026-12-30 — Windows FileManager TOCTOU boundary audit
- Re-audited the sanitized source archive attached to the successful CI run for `6f868ff838cc517c64d8625411f549e17784d09a`. `FileManager` uses descriptor-relative `O_NOFOLLOW` operations on POSIX, but its Windows fallback remains path-based and vulnerable to a concurrent local path-component replacement between validation and I/O.
- Clarified this distinction in `tools/file_manager.py`'s class documentation and `docs/SECURITY.md`. This is a transparency/documentation correction, not a code-level TOCTOU fix. Windows workspace reads, listings and writes must not be represented as race-safe against a concurrent untrusted local process.
- Windows process termination remains blocked before process lookup/approval because psutil maps `terminate()` to forced termination. Listing and inspection remain available.
- Full local suite against the source archive timed out after approximately 55% at the 300-second limit; no full-suite PASS is claimed. Exact-SHA CI for the source checkpoint `6f868ff` passed across the configured Linux/Windows Python matrix, Cloud/PostgreSQL integration, macOS workflow and Windows installer. The documentation commits below require fresh CI on their exact HEAD.
- Commits: `a8034fb95f480bdd509d7771738f1f6076c27ab3` (security boundary), `0ffad405d5486c61b65c6e3336c63fec288e202b` (FileManager class documentation), `20a853f6d82f716e7fd8ff5aa025e1899a4af243` (changelog). Windows TOCTOU implementation remains a high-priority open item; do not mark stages 6/7/17/18 complete.


## 2026-12-30 — Portable FileManager fallback regression coverage
- Commit: `34bc6d626f676ca139ad06d5d19e170faaff4be5` on `work/pc-first-no-model`.
- Added platform-independent tests that explicitly exercise the path-based FileManager fallback for bounded nested read/write/list operations and static symlink rejection (parent directory, leaf file, listing and writes).
- Local Python 3.13 targeted result: `tests/test_tools.py` — 36 passed. The test deliberately documents that static symlink rejection is not proof of TOCTOU resistance against a concurrent local process.
- Exact-commit CI runs were created for Astra tests, macOS compatibility and Windows installer; all were pending at the last check. Do not mark the test matrix complete until all three runs finish successfully.
- This change improves regression coverage only. It does not fix the Windows path-replacement race; Windows FileManager remains unsuitable as a security boundary against a concurrent untrusted local writer. Stages 6, 7, 17 and 18 remain IN PROGRESS/BLOCKED as already recorded.

## 2026-12-30 — Scheduler mutation ID validation
- Found an input-validation inconsistency: `get_job`, `reschedule` and `cancel_job` required canonical UUIDs, while `set_enabled` and `retry_job` passed unvalidated identifiers to SQL.
- Both mutation methods now call the shared canonical UUID validator before database access. Added regression coverage for malformed IDs and preserved `KeyError` semantics for valid-but-missing UUIDs.
- Commits: `0010d42dd0e2d93539b457127cbaed0908f2a742` (implementation), `316fc8f7c0c7141888419871d72280c5f62dfefa` (malformed-ID tests), `0502023e5d685e5d0995eb5a9cd5188c05e1ce7a` (missing-record regression).
- Pobrany i rozpakowany sanitizowany artefakt źródłowy z CI dla SHA `5b225cf84d09cc48e46042f68bb18c96380e5ceb`. Lokalnie: scheduler `48 passed`; automatyzacja/budżet/backup `104 passed`; orkiestracja/narzędzia/path guard `86 passed, 1 skipped`. Łącznie w tych ukierunkowanych zestawach: `238 passed, 1 skipped`. `compileall`, `scripts/check_project_stages.py` i `scripts/check_module_catalog.py` — PASS.
- Pełna lokalna suite: `1439 tests collected`; uruchomienie `pytest -q -W error::ResourceWarning` przekroczyło limit 300 s przy około 70% postępu. To nie jest pełny PASS. Podział na shard'y potwierdził dodatkowe zaliczone zestawy, ale jeden shard nie zakończył się przed limitem.
- Dla SHA `5b225cf` GitHub Actions Astra tests (Ubuntu/Windows Python 3.12/3.13), Cloud integration i demo package — PASS. Najnowszy HEAD `77e2bada00206eda8437d28a065abb7f3f52c603` różni się od `5b225cf` wyłącznie `docs/WORKSTREAMS_18.md`; jego nowe workflow push/PR nadal są w toku. Nie przenosić PASS ze starszego SHA na bieżący HEAD.

## 2027-01-01 — AI Gateway: offline contract coverage
- Branch: `work/pc-first-no-model`. Base HEAD before this block: `4c00377ff712574fa6de0c03179632781b2814d4`.
- Added offline tests in `tests/test_models.py` for default-off/no-network behavior, successful mocked OpenRouter request construction and usage settlement, missing credential/pricing gates, provider timeout settlement, and budget rejection before any HTTP client is created.
- Added stable exports in `models/__init__.py` for `RemoteModelClient`, `ModelDisabledError`, `BudgetLedger`, and `BudgetExceededError`.
- Updated `docs/MODELS.md` and `CHANGELOG.md` with test scope and activation safeguards.
- Safety boundary: no real API key, live provider request, paid inference, deployment, or account-side spending configuration was used. `AI_ENABLED` remains false by default. AI Gateway therefore remains `disabled` in the product readiness catalog until the owner-controlled provider activation gates and real-account E2E are completed.
- Verification status: source changes committed to the target branch; automated CI and local test execution have not yet been observed for the new head. Do not count this module as fully ready until CI passes. A live paid E2E is deliberately not run.

## 2027-01-01 — Memory: configurable local retention policy
- Branch: `work/pc-first-no-model`. Starting checkpoint: `6761dbc662fe14b0770071416179e66fd39b2d05`.
- Added immutable `MemoryRetentionPolicy` in `memory/retention.py`: validated default TTL and per-kind overrides (1 second to 10 years, or `None` for indefinite retention).
- `MemoryManager` now accepts an optional policy and applies it to new project-memory writes; a TTL explicitly supplied to a write takes precedence. Without a configured policy, legacy behavior is unchanged.
- Added explicit `MemoryManager.purge_expired_memory()` facade; no background worker or automatic conversation capture was introduced.
- Exported the policy from `memory`; added tests for policy defaults, per-kind overrides, explicit overrides, immutability and invalid values.
- Updated `docs/MEMORY.md`, `docs/MODULE_CATALOG.md`, `core/module_catalog.py` and `CHANGELOG.md`.
- Safety boundary: all storage remains local SQLite; no model inference, embeddings, provider calls, network transfer, or production activation was used. Retention is opt-in because legal/customer retention periods must be supplied by the operator. Existing records are not retroactively assigned TTL.
- Verification status: GitHub Actions for the latest commit are not yet confirmed. The new tests have not been independently executed in this session. Keep Memory at `partial` until CI and the remaining acceptance requirements (scheduled cleanup/owner retention decisions, broader privacy/legal readiness) are verified.


## 2027-01-01 — Wznowienie kolejki: testy skarbca UTC
- Wejściowy HEAD potwierdzony przez GitHub branch API: `7b03de2d4b41b7e4205102894bc537a1fe3a0f5e` na `work/pc-first-no-model`.
- Push CI dla wejściowego SHA: Astra tests `53202418005` FAILURE; Windows installer `53202418033` FAILURE; macOS compatibility `53202418024` FAILURE. Wszystkie trzy wykryły ten sam problem: pięć testów `tests/test_treasury.py` zakładało `2026-12`, podczas gdy `FinanceStore.add_entry()` zapisuje aktualny czas UTC, a bieżący miesiąc to 2027-01. Pozostałe testy przechodziły; Cloud integration job był PASS.
- Naprawa: `tests/test_treasury.py` używa `_CURRENT_MONTH = datetime.now(timezone.utc).strftime("%Y-%m")`; kod produkcyjny bez zmian. Commit testów `ee1088041fdf3dc4b8f2f21884315e5d2dc50c00`; dokumentacja architektury `68e2a8c262ab492c4bb7265e4683d585b8de565a`; katalog modułów `fe002f92b5516f25002e01b75330287bfa77d058`; changelog zaktualizowany osobnym commitem.
- Stan końcowy tej serii: oczekuje na CI dla końcowego HEAD; nie zwiększać milestone przed potwierdzonym PASS wszystkich wymaganych workflow.
- Następny krok: pobrać aktualny branch HEAD, odczytać wszystkie workflow push dla dokładnego SHA i logi; jeśli którykolwiek test skarbca nadal nie przejdzie, poprawić fixture lub implementację na podstawie logu i ponowić. Dopiero po 3/3 PASS rozpocząć następny blok kolejki.
- Nie wykonano merge, deploy, płatności, aktywacji płatnych API ani wysyłki ofert. Nie zmieniano master.


## 2027-01-02 — Wznowienie audytu na dokładnym HEAD i potwierdzenie CI
- Repozytorium: `Shvvit/ai-agent`; gałąź: `work/pc-first-no-model`; HEAD wejściowy: `dc78404195f5302304a2616a7cdc932741cefe45`; PR #4 pozostaje otwarty i niescalony.
- GitHub Actions dla dokładnego SHA `dc78404195f5302304a2616a7cdc932741cefe45`: Astra tests push run `53207674558` — PASS; Astra Windows installer push run `53207674530` — PASS; Astra macOS compatibility push run `53207674613` — PASS. Dla PR: Astra tests `53207677174`, Windows installer `53207677075`, macOS compatibility `53207677184` — wszystkie completed/success.
- Weryfikacja obejmuje aktualny commit, a nie starsze checkpointy zapisane w historycznych sekcjach tego dokumentu. Nie pobrano ani nie uruchomiono lokalnego source bundle w tej sesji; lokalny pełny test suite ma status NOT RUN.
- Audyt kodu potwierdza nadal otwarte wysokiego priorytetu: Windows FileManager fallback jest ścieżkowy i podatny na TOCTOU przy współbieżnej podmianie komponentu; izolacja OS Windows/macOS nie jest równoważna sandboxowi Linux; pełne browser/desktop E2E, adversarial i pomiary wydajności nadal nie są potwierdzone.
- Katalog projektu nadal nie daje wiarygodnego ważonego procentu kodu. Nie wyliczono arbitralnego procentu z 14 modułów, plików, commitów ani liczby testów.
- Nie wykonano merge, deploy, release, aktywacji usług, płatności ani kontaktu z klientami.


## 2027-01-02 — Windows FileManager: implementacja ochrony TOCTOU

- Commit bazowy implementacji: a808b3b9313af95d26dd751aa12a03f569f29956; nowy moduł tools/windows_file_manager.py zastępuje path-based Windows fallback.
- Windows workspace I/O otwiera łańcuch katalogów uchwytami bez delete-sharing, sprawdza final paths i reparse attributes, czyta pliki przez no-follow handle oraz odrzuca hardlinki.
- Atomowy zapis wykorzystuje plik tymczasowy otwarty z prawem DELETE i SetFileInformationByHandle(FileRenameInfo) przy przypiętym łańcuchu uchwytów katalogów; nie używa path-based os.replace.
- Dodano Windows-only testy rename/reparse/hardlink. Wyniki testów: NOT RUN w tej sesji; uruchomienie pełnej macierzy CI nastąpi po zakończeniu całej partii.
- Zmiana jest IMPLEMENTED, nie VERIFIED. Nie zmieniono granicy: Windows/macOS nadal nie wykonują niezaufanego kodu, a sandbox pozostaje Linux-only.


## 2027-01-02 — Windows FileManager CI checkpoint
- Final implementation and regression-test source is on branch work/pc-first-no-model at commit 54724b140d73c036d0df05098683c4f9b08df7d7 (before this state-only checkpoint).
- The Windows FileManager path-based fallback has been replaced by native pinned-handle reads/listing and handle-anchored atomic writes. Tests cover parent/leaf reparse points, hardlinks and rename denial while a directory handle is pinned.
- Local full test suite has not been run in this session. The source change is IMPLEMENTED, not VERIFIED; only exact-SHA GitHub Actions can promote it.
- The previous exact-SHA workflow run query did not yet expose new runs for the implementation commits. This checkpoint is being written through the GitHub Contents API to ensure a normal branch update event and obtain fresh CI evidence.


## 2027-01-02 — Windows FileRenameInfo compatibility correction
- Initial Windows CI exposed ERROR_INVALID_PARAMETER (87) for SetFileInformationByHandle(FileRenameInfo) when passing a relative filename together with a non-NULL RootDirectory handle.
- Corrected the rename request to pass RootDirectory=NULL and an absolute extended destination path. The source temporary file is still renamed by its open file handle; the complete parent directory chain remains pinned with handles that deny FILE_SHARE_DELETE, so path-component replacement cannot redirect the destination.
- The previous CI failure is recorded as a real regression; this correction is awaiting exact-SHA Windows/Linux/macOS CI.


## 2027-01-02 — Korekta regresji testu POSIX po Windows FileManager
- Aktualny punkt wejściowy: `f61864a500de5ffe210ab7fcc35123d57c0fc095` na `work/pc-first-no-model`.
- Analiza logów dokładnego SHA wykazała jedną wspólną porażkę Linux/macOS: test `test_file_manager_rejects_symlink_leaf_for_read_and_write` (POSIX) błędnie konstruował `WindowsWorkspaceAccess`, który celowo odmawia działania poza Windows. Test wykonywał też ten blok dwukrotnie.
- Usunięto wyłącznie błędne wywołania Windows z testu POSIX. Weryfikacja symlinków Windows pozostaje w osobnych testach oznaczonych `skipif(os.name != 'nt')`; implementacja bezpieczeństwa nie została osłabiona.
- Commit poprawki: `a2045f235549abff4b518207682f62acd3ea62b3`. Status: IMPLEMENTED; pełne Linux/Windows/macOS CI dla dokładnego SHA oczekuje. Nie oznaczać jako VERIFIED do czasu PASS.
- Ostatni wynik przed poprawką: Linux 1,419 passed, 31 skipped, 1 failed (Python 3.13); analogiczna jedna porażka na Python 3.12 i macOS; Windows Python 3.12/3.13 PASS; Cloud/PostgreSQL PASS; Windows installer PASS.


## 2027-01-02 — Memory retention explicit override correction (IMPLEMENTED; final verification pending)
- `MemoryManager.remember_project()` previously treated an explicitly supplied `ttl_seconds=None` as if the argument had been omitted, so a configured `MemoryRetentionPolicy` could not be overridden to keep one item indefinitely. This contradicted `docs/MEMORY.md`.
- Added a private sentinel for the omitted-argument case. Omitted `ttl_seconds` uses the configured per-kind/default policy; explicit `None` means no expiry; an explicit integer remains a per-entry override.
- Added regression coverage for default policy, per-kind policy and explicit permanent override in `tests/test_memory.py`.
- Updated `docs/MEMORY.md`. Implementation and regression are committed; tests are intentionally deferred to the requested final verification phase. Do not mark VERIFIED until final suite/CI on exact SHA passes.


## 2027-01-02 — Memory TTL and model-ledger input hardening (IMPLEMENTED; final verification pending)
- Fixed `MemoryManager.remember_project()` so an omitted `ttl_seconds` argument uses the configured retention policy while explicit `ttl_seconds=None` means permanent retention. Added a regression test covering default, per-kind and explicit override behavior. Updated `docs/MEMORY.md`.
- Bounded `BudgetLedger.settle()` actual costs to the supported 0–1,000,000,000 PLN ledger range. Oversized values now fail validation before any reservation state changes, avoiding SQLite integer overflow and preserving the reservation for a valid settlement. Added a regression test and updated `docs/MODELS.md`.
- Code commits: `03b81b4`, `2e02ad5`, `d845a4a`, `fca751b`; documentation commits include `42f4302`, `250fbf0` and this state entry. These changes are IMPLEMENTED only; tests are deferred to the consolidated final phase per current execution order.


## 2027-01-02 — Model budget overrun visibility (IMPLEMENTED; final verification pending)
- `BudgetLedger.status()` now exposes `over_budget_pln` alongside committed and remaining amounts. This makes provider usage that exceeds a conservative pre-request reservation visible instead of showing only a zero-clamped remaining balance.
- Added regression coverage for a provider settlement above the configured monthly limit and documented the `/budget` output. This does not claim a provider-side hard spending cap; independent provider controls remain required.
- Implementation/test commits: `816e7f9`, `5e2bb33`; documentation commit: `3b848de`. Final tests are deferred to the consolidated verification phase.


## 2027-01-02 — Checkpoint implementacji przed zbiorczą rundą testów
- Aktualny HEAD: `91987f3e2afb2e3b0678923603c2979e01ae8b67` na `work/pc-first-no-model`.
- W tej partii naprawiono regresję testu POSIX dla Windows-only FileManager, poprawiono semantykę jawnego `ttl_seconds=None`, ograniczono zakres kosztu księgowania modelu do obsługiwanego zakresu SQLite i dodano widoczność przekroczenia miesięcznego budżetu.
- Dodane regresje: `tests/test_memory.py` (jawny brak TTL przy skonfigurowanej polityce), `tests/test_models.py` (koszt settlement poza zakresem oraz widoczność przekroczenia limitu).
- Zmienione pliki kodowe: `memory/manager.py`, `models/budget.py`, `tests/test_memory.py`, `tests/test_models.py`, `tests/test_tools.py` (poprzednia korekta POSIX). Dokumentacja: `docs/MEMORY.md`, `docs/MODELS.md`, `PROJECT_STATE.md`, `CHANGELOG.md`.
- Commity kodowe/testowe w tej partii: `a2045f2`, `03b81b4`, `2e02ad5`, `d845a4a`, `fca751b`, `816e7f9`, `5e2bb33`; pozostałe commity dokumentują stan i kontrakty.
- Zgodnie z aktualną kolejnością pełna runda testów pozostaje odłożona do zakończenia implementacji. Nie przedstawiać żadnego z nowych testów jako uruchomionego ani zaliczonego. Wcześniejsze CI dla `a2045f2` nie obejmuje późniejszych commitów.
- Nadal otwarte są duże zakresy z 18-etapowego trackera, w szczególności równoważny sandbox Windows/macOS, pełne E2E/adversarial/performance, trwałe checkpointy i anulowanie orkiestracji, powiadomienia zewnętrzne, pełne uzgadnianie płatności i Cloud, dynamiczny backend Product Factory oraz automatyzacja driftu dokumentacji. Nie jest to 100% projektu.


## 2027-01-02 — Event journal corruption/depth hardening (IMPLEMENTED; final verification pending)
- `EventBus` journal startup now treats `RecursionError` from deeply nested persisted JSON as a corrupted journal, closes the opened SQLite connection and raises the existing sanitized `RuntimeError` instead of leaking an unexpected recursion exception or leaving a partially initialized handle.
- Added a regression using a deliberately over-nested persisted payload and documented fail-closed startup behavior. Tests remain deferred to the consolidated final phase.
- Code/test commits: `57948f8`, `31161a4`; documentation commit: `eb93b00`.


## 2027-01-02 — Budget SQLite transaction startup cleanup (IMPLEMENTED; final verification pending)
- `BudgetLedger._connection()` previously executed `BEGIN IMMEDIATE` before entering its `try/finally`, so a lock/SQLite error during transaction startup could bypass `close()`.
- Moved connection setup and transaction begin inside the guarded lifecycle; rollback remains best-effort through the existing exception path and the connection is always closed in `finally`.
- Added a regression using a failing connection stub to prove `close()` runs when `BEGIN IMMEDIATE` raises. Tests remain deferred.
- Code/test commits: `36b3539`, `7ffed4d`.


## 2027-01-02 — Repository-wide SQLite setup failure cleanup (IMPLEMENTED; final verification pending)
- The initial BudgetLedger audit exposed the same connection leak pattern in multiple stores: PRAGMA setup and/or `BEGIN IMMEDIATE` ran before the context manager's `try/finally`, so SQLite lock/setup errors could bypass connection close.
- Moved all setup statements inside guarded `try/finally` blocks in `security/audit.py`, `business/outreach.py`, `business/treasury.py`, `business/proposals.py`, `automation/scheduler.py`, `storage/finance_store.py`, `business/payment_control.py`, `business/pipeline.py`, `business/analytics_history.py`, and `storage/workspace_store.py`.
- Hardened `business/order_notifications.py` to close the connection if its explicit transaction setup fails.
- Added `tests/test_storage_lifecycle.py`, parameterized across 12 storage components, to simulate setup/lock failures and assert the SQLite handle is closed. Existing BudgetLedger begin-failure test remains.
- Updated `docs/SECURITY.md` with the connection lifecycle contract. Tests are intentionally deferred to the final consolidated test phase.


## 2027-01-02 — Final sweep of SQLite connection setup paths (IMPLEMENTED; final verification pending)
- A repository-wide search found three additional wrappers with setup statements outside `try/finally`: `business/projects.py`, `api/order_intake.py`, and `security/execution_gate.py`. Their setup statements are now guarded as well.
- Expanded `tests/test_storage_lifecycle.py` to cover these three stores. The regression matrix now covers 15 SQLite store/connection paths plus the dedicated BudgetLedger transaction-begin regression.
- Updated `docs/SECURITY.md`. Tests remain deferred until implementation is complete.


## 2027-01-02 — TaskStore connection setup cleanup (IMPLEMENTED; final verification pending)
- The final `sqlite3.connect` search identified `storage/task_store.py` as one remaining context manager that configured row factory/PRAGMAs before entering `try/finally`. Those setup calls now run inside the guarded lifecycle.
- Added `TaskStore` to `tests/test_storage_lifecycle.py` and updated the documented storage coverage. The regression matrix now covers 16 storage paths plus the dedicated transaction-begin failure test.
- Code/test commits: `f841b46`, `d97ad20`; documentation commit: `cf317cf`. Tests remain deferred.


## 2027-01-02 — EventBus journal setup handle ownership (IMPLEMENTED; final verification pending)
- The EventBus opened SQLite and performed PRAGMA/schema setup before assigning the connection to `self._journal`; an initialization error before assignment could leak the handle. The handle is now owned by the bus immediately after open, and the existing failure path closes it.
- Schema incompatibility is now normalized through the same sanitized startup failure path. Added regression coverage for a simulated SQLite lock during journal initialization; the deep-JSON regression remains.
- Code/test commits: `3cfc966`, `9a88989`; documentation commit: `05613e7`. Tests remain deferred.


## 2027-01-02 — Consolidated implementation checkpoint (tests intentionally deferred)
- Source checkpoint before this state update: `4c5ea327c9e69ecfabf6aa0a67a5fb87f491e62b`; branch: `work/pc-first-no-model`. No changes were made to `master`; no merge, deployment, release, payment activation or customer contact was performed.
- Implemented fixes in this batch: POSIX/Windows test isolation; explicit permanent override for configured memory TTL; bounded model-ledger settlement inputs; monthly budget overrun visibility; cleanup of SQLite handles when transaction/PRAGMA/schema initialization fails across the local stores and EventBus; fail-closed handling for excessively nested event journal JSON.
- Added regression coverage in `tests/test_memory.py`, `tests/test_models.py`, `tests/test_core.py`, and new `tests/test_storage_lifecycle.py` (16 storage paths plus EventBus journal setup/depth cases).
- Updated `docs/MEMORY.md`, `docs/MODELS.md`, `docs/EVENT_BUS.md`, `docs/SECURITY.md`, `PROJECT_STATE.md`, and `CHANGELOG.md`.
- Full unit/integration/E2E/security/performance tests have intentionally NOT been run in this implementation phase, per the requested order. Do not mark new changes VERIFIED. The next verification phase must run the full suite, platform matrix and exact-SHA CI, fix failures, and repeat affected tests.
- Whole-project completion remains below 100% and is not yet quantifiable: major known code gaps remain in OS-level sandbox parity, subprocess/hard cancellation, durable event delivery/module state, Cloud/UI E2E, workflow/notification integrations, payment reconciliation, dynamic Product Factory backend, analytics UI and automated documentation drift. Owner-only production/PC/legal gates remain separately blocked.


## 2027-01-02 — Weryfikacja Windows FileManager na dokładnym SHA

- Aktualny checkpoint: `67e1ff8559c606a726c4ecaae7d4306f8323e901` na `work/pc-first-no-model`.
- GitHub Actions dla dokładnego SHA: Astra tests push `53229378258` i PR `53229382100`; Windows installer push `53229378365` i PR `53229381956`; macOS compatibility push `53229378360` i PR `53229382076`. Wszystkie 6 workflow zakończyły się PASS.
- Astra tests potwierdziły macierz Ubuntu/Windows Python 3.12/3.13, integrację PostgreSQL/Cloud, smoke test paczki demo oraz audyt zależności. Windows installer potwierdził build i smoke test instalatora, uruchomienia i bezpiecznej deinstalacji. macOS potwierdził testy Python 3.12/3.13.
- Windows FileManager: testy regresyjne przypiętych katalogów, reparse points, hardlinków i atomowego rename są teraz potwierdzone przez dokładny Windows CI. Status tego konkretnego wymagania podniesiono z IMPLEMENTED do VERIFIED dla SHA powyżej.
- Ten wynik nie potwierdza pełnej izolacji niezaufanego kodu na Windows/macOS, pełnych testów adversarial/E2E/performance ani gotowości produkcyjnej.
- Nie wykonano merge, deploy, release, aktywacji płatności ani kontaktu z klientami. PR #4 pozostaje otwarty i niescalony; `master` bez zmian.



## 2027-01-02 — Event journal bounded recovery
- Dodano kontrolę rozmiaru payload_json wykonywaną po stronie SQLite przed materializacją danych w Pythonie. Uszkodzony lub ręcznie zmodyfikowany rekord przekraczający max_payload_bytes blokuje start EventBus w trybie fail-closed.
- Dodano regresję w tests/test_core.py dla payloadu większego niż limit. Zmiana oczekuje na testy i CI dla dokładnego SHA; do czasu PASS status IMPLEMENTED, nie VERIFIED.


## 2027-01-02 — CI ResourceWarning enforcement
- Włączono `-W error::ResourceWarning` dla pełnych testów na Ubuntu, Windows i macOS oraz dla osobnego zestawu Cloud messaging.
- Celem jest wykrywanie regresji cyklu życia uchwytów plików/SQLite w każdej wspieranej platformie. Poprzedni lokalny wynik z takim filtrem nie zastępuje nowego CI.
- Status: IMPLEMENTED; wymaga exact-SHA CI na nowym HEAD.


## 2027-01-02 — Cloud PostgreSQL restore integration coverage
- Dodano pełny backup → modyfikacja danych → restore → weryfikacja roundtrip dla rzeczywistych skryptów PostgreSQL, uruchamiany wyłącznie w izolowanym jobie CI z tymczasową bazą.
- Test sprawdza checksum, jawne potwierdzenie celu i przywrócenie zawartości. Tymczasowa baza jest usuwana po teście.
- Status: IMPLEMENTED; wymaga exact-SHA CI. Nie zastępuje restore rehearsal na środowisku właściciela ani pomiarów RPO/RTO.


## 2027-01-02 — Event journal recovery scan bounded to retained window
- Ograniczono kontrolę rozmiaru do ostatnich `history_limit` rekordów, które zostaną odtworzone. Starsze rekordy poza oknem historii nie są ładowane ani skanowane w Pythonie.
- Dodano regresję potwierdzającą, że stary oversized rekord poza retained history nie blokuje odtworzenia najnowszego poprawnego zdarzenia; oversized rekord w aktywnym oknie nadal fail-closed.
- Status: IMPLEMENTED; wymaga exact-SHA CI.


## 2027-01-02 — Restore drill: fail-closed negative cases
- Rozszerzono izolowany PostgreSQL roundtrip o błędną nazwę bazy i podrobiony checksum. Obie próby muszą zostać odrzucone, a rekord po stronie celu ma pozostać bez zmian przed właściwym restore.
- Status: IMPLEMENTED; oczekuje na exact-SHA CI.


## 2027-01-02 — PostgreSQL restore drill client compatibility fix
- Naprawiono niezgodność pg_restore 17 → PostgreSQL 16 przez uruchamianie klienta z obrazu `postgres:16` używanego także przez usługę CI.
- Wrappery są tworzone wyłącznie w tymczasowym katalogu testu, używają hostowego UID/GID i współdzielonego `/tmp`; nie zmieniają globalnego środowiska ani instalacji produkcyjnej.
- Status: IMPLEMENTED; poprzedni test wykrył wersję klienta, a nowy exact-SHA CI musi potwierdzić pełny roundtrip.


## 2027-01-02 — Unraisable resource warnings enforced across CI
- Po usunięciu niezamkniętego połączenia SQLite w teście EventBus, filtr `PytestUnraisableExceptionWarning` rozszerzono na pełne testy Ubuntu/Windows, Cloud integration i Windows installer.
- MacOS Python 3.12: 1439 passed, 37 skipped; test przeszedł z filtrem ResourceWarning + PytestUnraisableExceptionWarning.
- Status rozszerzenia filtra na Ubuntu/Windows: IMPLEMENTED; wymaga exact-SHA CI.


## 2027-01-02 — Cross-platform performance smoke threshold
- Windows CI ujawnił flakiness limitu 20 s dla 100 zapisów SQLite (24,56 s na runnerze). Podniesiono limit do 45 s, pozostawiając kontrolę pamięci <64 MiB.
- Status: IMPLEMENTED; wymaga exact-SHA rerun na Windows/macOS/Linux.


## 2027-01-02 — Exact-SHA checkpoint: EventBus, restore drill and cross-platform CI

- Zweryfikowany HEAD: c593b29afe93fa196160a5baa945ee5a3dbade19 na work/pc-first-no-model; PR #4 otwarty i niescalony.
- Dokładny CI dla tego SHA: Astra tests push 53288876429 PASS i PR 53288880115 PASS; macOS compatibility push 53288876417 PASS i PR 53288880106 PASS; Windows installer push 53288876409 PASS i PR 53288880070 PASS. Łącznie 6/6 workflow PASS.
- Astra tests: Ubuntu Python 3.12/3.13 — po 1444 passed, 32 skipped; Windows Python 3.12/3.13 — po 1426 passed, 50 skipped. macOS Python 3.12/3.13 — po 1439 passed, 37 skipped. Brak błędów; filtry ResourceWarning i PytestUnraisableExceptionWarning aktywne.
- Cloud integration: PostgreSQL messaging 3 passed; tenancy/admin 19 passed; rzeczywisty backup → zmiana rekordu → restore 1 passed. Test odrzuca złą nazwę bazy i podrobiony checksum bez modyfikacji celu; poprawny restore przywraca oryginalny rekord. Używa klienta PostgreSQL 16 zgodnego z serwerem i wyłącznie tymczasowej bazy CI.
- EventBus: SQLite sprawdza długość payloadu po stronie bazy przed materializacją; kontrola obejmuje tylko ostatnie history_limit rekordów. Regresje dla oversized payloadu i starego rekordu poza retained history przeszły na dokładnym SHA. Wymaganie jest VERIFIED.
- Zlikwidowano niezamknięte połączenie SQLite w teście EventBus; ścisłe ostrzeżenia nie wykryły dalszych wycieków na Ubuntu, Windows ani macOS.
- Cross-platform order-intake smoke test: limit czasu 45 s (poprzedni 20 s był niestabilny na Windows CI; zmierzono 24,56 s), limit pamięci nadal <64 MiB.
- Package smoke tests: wheel install, CLI startup, worker entry point i uninstall PASS; customer-ready demo package PASS; dependency audit: brak znanych podatności. Windows installer build PASS.
- Ten checkpoint nie oznacza 100% całego projektu. Nierozwiązane pozostają m.in. równoważny sandbox OS Windows/macOS, pełne browser E2E/adversarial, trwała dostawa zdarzeń, pełny workflow/notifications, per-role budgets/idempotency, owner restore rehearsal/RPO/RTO, legal/privacy i odbiór na PC właściciela.
- Nie wykonano merge, deploy, release, transakcji, aktywacji płatnych usług ani kontaktu z klientami.



## 2027-01-02 — Windows graceful process-close support (IMPLEMENTED; CI pending)
- Added handle-identity-checked WM_CLOSE delivery to top-level windows after action-bound approval. The HWND owner PID is re-opened and its creation time checked through GetProcessTimes; SendMessageTimeoutW is bounded.
- No TerminateProcess/psutil.terminate/taskkill fallback exists. No verified window means no termination; ignored close requests are not escalated.
- Added three regressions for successful graceful request, no-window fail-safe and sanitized native API errors. Exact-SHA Windows CI is pending; do not mark VERIFIED until it passes.


## 2027-01-02 — Windows process-close review hardening
- Declared the EnumWindows callback ABI and LPARAM width explicitly with ctypes argtypes/restype, avoiding default ctypes argument conversion on 64-bit Windows.
- Corrected the main security overview to describe the implemented handle-checked WM_CLOSE behavior rather than the removed blanket Windows block.
- This is documentation/ABI declaration hardening; the Windows workflow for the code SHA remains the required platform verification.


## 2027-01-02 — Windows EventBus concurrency test timeout (FIXED; CI pending)
- Windows Python 3.12 CI on the process-manager change reported 1 failure: the cross-thread EventBus journal test still had a worker alive after a 3-second join. 1427 other tests passed and 50 were skipped; no publish exception was reported.
- Reviewed the implementation: one RLock serializes use of the shared SQLite connection and the connection is opened with check_same_thread=False. The observed assertion was the test's wall-time guard, not a SQLite error or data-integrity assertion.
- Replaced four independent 3-second joins with a single monotonic 10-second deadline and an explicit list of still-alive worker names. This preserves a finite deadlock guard while tolerating runner contention. The test still verifies zero handler failures, 40 in-memory events, 40 persisted rows and 40 events after restart.
- Must pass exact-SHA Windows 3.12/3.13 CI before this is treated as fixed.


## 2027-01-02 — Order notification cursor hardening
- Implemented durable composite cursor `(created_at, id)` and bounded keyset pagination for order notifications.
- New orders are drained in batches rather than silently lost when more than 500 arrive between polls.
- Initial poll seeds existing history without notifications; deduplication and cursor advance commit atomically.
- Added regression coverage for 505 queued orders, equal timestamp tie-breaking and invalid adapter contracts.
- Current branch head before this change: `65e2feb03b8cbe4d91f111914bbcaf9387fd490e`. Exact-SHA CI pending for this change.

- Follow-up: composite SQLite index `(created_at, id)` and restart-resume regression added; exact-SHA CI pending.

- Compatibility migration: pre-cursor notification databases are upgraded without replaying historical orders; empty legacy databases still deliver future orders.
