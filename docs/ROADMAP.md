# Astra City — roadmapa i kryteria odbioru

Roadmapa odzwierciedla rzeczywisty stan kodu i wymagań, a nie samą obecność plików. Priorytetem jest powtarzalna, bezpieczna dostawa pierwszego statycznego produktu klientowi. Pełny generator aplikacji, publiczny cloud i płatności nie są warunkiem pierwszego lokalnego demo, ale pozostają osobnymi zakresami.

## Bieżący stan

- Aktywny branch integracyjny: `work/pc-first-no-model`.
- Audytowany dokumentacyjny HEAD: `9ed3d46416229978321433375abc48a82fee1e75` (2026-12-28); szczegółowy raport: [AUDIT_2026-12-28.md](AUDIT_2026-12-28.md).
- CI dokładnego HEAD: Astra tests, macOS compatibility i Windows installer — PASS; PostgreSQL/cloud integration, package smoke, demo Product Factory i dependency audit — PASS.
- Testy: Linux Python 3.12/3.13 po 1348 passed, 20 skipped; Windows Python 3.12/3.13 po 1326 passed, 42 skipped; macOS Python 3.12/3.13 po 1343 passed, 25 skipped.
- Tracker 18 × 3: 29 ukończonych, 2 częściowe, 23 otwarte; ważony postęp śledzonego zakresu 55,6% (nie procent LOC). Katalog modułów: 1/14 ready_local (7,1%), 12 partial, 1 disabled. Public launch: NOT READY.
- Dla dokumentacyjnego SHA `57f9832` lokalny pełny zestaw również wyniósł **1050 passed, 9 skipped, 0 failed**; PR checks są PASS, a push workflows Astra tests i Windows installer zakończyły się sukcesem. MacOS push workflow pozostaje w kolejce GitHub Actions w chwili tego wpisu.
- CI potwierdziło Linux/Windows Python 3.12/3.13, macOS Python 3.12/3.13, PostgreSQL integration, dependency audit, demo package generation/verification oraz Windows installer build/smoke test.
- Dependency audit: brak znanych podatności; własny pakiet `astra-ai` został pominięty przez pip-audit, ponieważ nie istnieje w PyPI.
- Katalog modułów: 14 obszarów; 1 `ready_local`, 12 `partial`, 1 `disabled`. Produkcyjne wdrożenie i publiczne przyjmowanie danych klientów: NOT READY.

## Priorytet 0 — stabilny zintegrowany baseline

- [x] Zachować branch historyczny i odseparować prace w feature branch.
- [x] Dodać ochronę case-insensitive dla automatycznie zbieranych assets i podglądu assets.
- [x] Dodać POSIX descriptor-relative traversal z `O_NOFOLLOW`, kontrolą tożsamości katalogów/plików i testami wyścigów.
- [x] Dodać Windows handle-pinned odczyt plików przez CreateFileW/OPEN_REPARSE_POINT, przypięcie uchwytów workspace i produktu, kontrolę final path oraz identity przed/po odczycie; testy Windows 3.12/3.13 PASS.
- [x] Zastąpić path-based directory enumeration handle-relative traversal; dodać deterministyczny Windows test, który potwierdza blokadę rename katalogu podczas enumeracji (CI SHA `1db3bff0bcd3422dd0960a08a69247ece20985e4` — PASS).
- [x] Potwierdzić pełnym CI commit `45e5028`: Astra tests, macOS compatibility i Windows installer — PASS.
- [x] Potwierdzić pełnym CI nową równoległą orkiestrację na HEAD `33b29f1a` (Astra tests, macOS, Windows installer; push i PR).
- [x] Przeprowadzić przegląd zmian i zintegrować zweryfikowaną linię Astra City do `master` (PR #3, merge commit `dbb30c79`).
- [x] Zautomatyzować audyt driftu dokumentacji względem katalogu modułów (`scripts/check_module_catalog.py` + test CLI).

## Priorytet 1 — Product Factory i pierwsza dostawa

- [x] Utworzyć produkt, przejść cykl stanów i generować statyczny HTML.
- [x] Wykonywać deterministyczne QA i wiązać zatwierdzony artefakt z SHA-256.
- [x] Tworzyć i weryfikować ZIP v1/v2, manifest i integralność plików.
- [x] Zbierać assets z limitami liczby/rozmiaru, ochroną symlinków i kontrolą kolizji nazw.
- [x] Dodać kompletny fikcyjny przykład produktu generowany przez rzeczywisty pipeline; ZIP jest publikowany jako artefakt CI.
- [ ] Wykonać ręczny przegląd przeglądarkowy/responsywny przykładowego produktu na komputerze.
- [x] Dodać automatyczną walidację lokalnych celów plików i kotwic w demo PL/EN oraz portfolio; test odrzuca ścieżki wychodzące poza katalog `web/`.
- [ ] Przeprowadzić ręczny audyt czytelności, responsywności i dostępności w rzeczywistej przeglądarce.
- [ ] Zweryfikować odtworzenie paczki na czystym środowisku bez danych roboczych.

## Priorytet 2 — Desktop i instalacja

- [x] Utrzymywać CLI, desktop i instalatory Windows.
- [x] Sprawdzać kompatybilność Python 3.12/3.13 na Linux, Windows i macOS w CI.
- [x] Budować i smoke-testować instalator Windows w GitHub Actions.
- [ ] Wykonać odbiór na fizycznym komputerze użytkownika: instalacja, pierwsze uruchomienie, restart, backup/restore, deinstalacja.
- [ ] Dodać podpisany kanał aktualizacji, migracje danych i rollback.
- [ ] Dodać pełny test UI/desktop E2E i przegląd dostępności.

## Priorytet 3 — AI i agenci

- [x] Pozostawić AI Gateway domyślnie wyłączony.
- [x] Wprowadzić rejestr ról, tryb sekwencyjny i równoległy do trzech beznarzędziowych specjalistów.
- [x] Potwierdzić pełnym CI nową ścieżkę równoległą na head PR (Linux/Windows/macOS, Python 3.12/3.13).
- [x] Dodać trwały zapis uruchomień orkiestracji w lokalnym SQLite, historię metadanych i ponowienie całego zadania po awarii dla ról bez narzędzi workspace.
- [x] Dodać checkpointy per rolę, wznowienie wyłącznie niedokończonych kroków i heartbeat lease co 60 sekund.
- [ ] Dodać niezależne limity/model routing per rola; skutki zewnętrzne nadal wymagają osobnej idempotencji.
- [ ] Rozdzielić konfiguracje modeli i limity kosztów per rola.
- [ ] Dodać opcjonalne testy live z dostawcą wyłącznie po osobnej zgodzie właściciela i ustawieniu limitu po stronie dostawcy.
- [ ] Nie włączać płatnych modeli ani usług automatycznie.

## Priorytet 4 — Cloud i produkcyjne dane

- [x] Utrzymywać oddzielny profil cloud z PostgreSQL i kontrolą dostępu.
- [x] Pozostawić publiczną rejestrację wyłączoną domyślnie.
- [ ] Zweryfikować wdrożenie testowe na zatwierdzonym koncie i środowisku.
- [ ] Dodać przeglądarkowe E2E: rejestracja, logowanie, CSRF, izolacja tenantów, intake, panel admina, backup i restore.
- [ ] Skonfigurować trwałe kopie zapasowe, monitoring, alerty, retencję i procedurę incydentu.
- [ ] Uzupełnić prawdziwe dane administratora, politykę prywatności, regulamin, podstawy przetwarzania i proces żądań osób.
- [ ] Nie przyjmować prawdziwych danych klientów przed przejściem wszystkich bramek z `docs/LAUNCH_READINESS.md`.

## Priorytet 5 — CRM, sprzedaż i finanse

- [x] Prowadzić lokalne leady, historię, zadania, szkice ofert i raporty.
- [x] Utrzymywać lokalną ewidencję finansową bez transferu środków.
- [x] Przetestować lokalny, symulowany przebieg: lead → brief → zakres → szkic oferty → zatwierdzenie → produkt → QA → ZIP → przekazanie (test integracyjny; bez kontaktu i płatności).
- [x] Dodać lokalny, append-only rejestr decyzji właściciela, migawkę SHA-256 zakresu i historię rewizji; poprzedni zatwierdzony zakres pozostaje niezmieniony. Nie jest to podpis ani dowód zewnętrznej akceptacji klienta.
- [ ] Nie automatyzować outreachu, umów ani płatności bez osobnej autoryzacji.
- [ ] Zapewnić udział rodzica/opiekuna prawnego w umowie, podatkach i płatności, jeżeli wymagają tego przepisy i sytuacja właściciela projektu.

## Priorytet 6 — Automatyzacja i analityka

- [x] Utrzymywać scheduler SQLite z dzierżawami, retry i dead-letter.
- [x] Zapisywać zagregowaną historię KPI bez PII.
- [ ] Dodać wizualny edytor ograniczonych workflow i walidację zależności.
- [ ] Dodać niezawodne kanały powiadomień z deduplikacją i zgodą użytkownika.
- [ ] Dodać wykresy KPI w panelu i atrybucję rentowności end-to-end.
- [ ] Zweryfikować idempotencję każdego handlera ze skutkami zewnętrznymi.

## Priorytet 7 — Security i niezawodność

- [x] Ograniczać dostęp do workspace, rozmiary plików i operacje narzędzi.
- [x] Prowadzić hash-chained audit log i sprawdzać integralność backupów.
- [x] Odmawiać wykonania kodu bez Linux sandboxa zamiast używać niezabezpieczonego fallbacku.
- [ ] Dodać adversarial testy path traversal, symlink/race, ZIP bombs, archive extraction i auth/session abuse.
- [x] Odrzucać zastrzeżone nazwy urządzeń Windows (CON/PRN/AUX/NUL/COM/LPT) także z rozszerzeniem; 16 testów granicznych PASS lokalnie.
- [ ] Zaprojektować równoważną izolację OS dla Windows/macOS lub trwale wyłączyć te możliwości na tych platformach.
- [ ] Przećwiczyć backup/restore po awarii i potwierdzić RPO/RTO dla docelowego hostingu.
- [ ] Wykonać niezależny przegląd bezpieczeństwa przed publicznym uruchomieniem.

## Priorytet 8 — pierwszy płatny klient

- [x] Przygotować fikcyjne demo i playbook dostawy bez fałszywych referencji.
- [ ] Potwierdzić rzeczywisty brief potencjalnego klienta i zakres bez obiecywania niezaimplementowanych funkcji.
- [ ] Przygotować indywidualny zakres, wycenę, kryteria odbioru i ograniczenia.
- [ ] Uzyskać zgodę odpowiedzialnego dorosłego na warunki, umowę, podatki i płatność.
- [ ] Zbudować i sprawdzić demo na danych nieprodukcyjnych.
- [ ] Przekazać ZIP, zebrać akceptację i odnotować przychód dopiero po rzeczywistym potwierdzeniu płatności.

## Definicja ukończenia

100% wymaga zielonego CI na finalnym zintegrowanym SHA, przejścia wszystkich krytycznych workflow, testów bezpieczeństwa i odzyskiwania, dokumentacji zgodnej z kodem, poprawnej instalacji oraz powtarzalnego przykładowego procesu dostawy. Produkcyjna gotowość cloud i gotowość prawna do danych klientów są osobnymi bramkami i nie mogą być wywnioskowane z zielonego CI.

---

## Product Factory v2 — aktualny stan

Builder i verifier ZIP v2 są zintegrowane z BusinessPipeline oraz CLI. Dostępne są osobne komendy tworzenia i weryfikacji, automatyczne zbieranie zasobów z katalogu produktu z ochroną przed symlinkami i limitami oraz zachowana ścieżka v1.

### Następny blok: asset workflow i odbiór produktu
1. Zweryfikować granice ścieżek, katalogów, nazw i limitów dla automatycznie zbieranych assets.
2. Dodać testy regresji dla pustego katalogu assets, zagnieżdżonych katalogów, kolizji nazw i zmiany zasobu pomiędzy QA a pakowaniem.
3. Ujednolicić podgląd/listę zasobów z pipeline i CLI bez wykonywania plików użytkownika.
4. Uruchomić pełne CI dla końcowego SHA; nie zwiększać milestone przy niepełnym lub nieudanym CI.

ZIP v2 pozostaje lokalnym eksportem. Automatyczna wysyłka, publikacja i produkcyjne wdrożenie są poza zakresem.

### Bieżące zabezpieczenia assets
Dodano testy dla kolizji zastrzeżonego manifestu i podmiany zatwierdzonego HTML w jawnej mapie plików. Oczekują na pełne CI. Kolejne przypadki: pusty katalog assets, zagnieżdżone pliki i stabilność pakowania.


### Korekta testu granicy manifestu — 2026-12-23
Logi CI wykazały błędne założenie testu: zasób `assets/MANIFEST.JSON` nie jest kolizją z głównym wpisem ZIP `manifest.json`. Test zmieniono na weryfikację poprawnego zachowania zagnieżdżonego zasobu i końcowej weryfikacji paczki. Po CI PASS kontynuować przypadki pustych assets, głębokich katalogów, nazw kolizyjnych i stabilności pakowania.

### Odbiór assets ZIP v2 — kolejny przyrost
- [x] Udokumentować semantykę pustego katalogu i ścieżek zagnieżdżonych.
- [x] Potwierdzić testy pustego i zagnieżdżonego assets w pełnym CI dla kodu commita `3a518b6`.
- [x] Dodać stabilny test integralności przy zmianie zasobu w trakcie przygotowywania paczki; potwierdzony pełnym CI dla SHA `4d023b1`.
- [ ] Kontynuować odbiór kolejnych modułów Product Factory.


### Stabilność snapshotu assets — 2026-12-25
- [x] Zdefiniować kontrakt: paczka wykorzystuje spójne bajty assets przechwycone podczas odczytu.
- [x] Potwierdzić test regresji snapshotu w pełnym CI dla SHA `4d023b1` (pełne workflow push/PR).
- [ ] Kontynuować pełny odbiór Product Factory i pozostałych modułów; nie podnosić oceny ukończenia bez kompletnych kryteriów.


### Granice automatycznego zbierania assets — 2026-12-25
- [x] Potwierdzić stabilny snapshot bajtów assets podczas budowania ZIP v2 w pełnym CI (commit `57b9a51`).
- [x] Potwierdzić odrzucanie assets przekraczających 2 MiB na plik i 8 MiB łącznie (testy w `test_delivery_package.py`; pełne CI na HEAD `33b29f1a`).
- [x] Potwierdzić odrzucanie zagnieżdżonych symlinków, kolizji case-insensitive i plików specjalnych (testy w `test_delivery_package.py`; pełne CI na HEAD `33b29f1a`).
- [ ] Po pełnym CI kontynuować odbiór całego Product Factory: scenariusz od utworzenia produktu do zweryfikowanego pakietu i dokumentacji przekazania.


### Kolizje ścieżek assets — 2026-12-25
- [x] Dodać wykrywanie kolizji case-insensitive w collectorze ZIP v2 i podglądzie assets.
- [x] Potwierdzić poprawkę pełnym CI na Windows, Linux i macOS dla HEAD `33b29f1a` (push i PR).


## Orkiestracja specjalistów — 2026-12-25

- [x] Dodać równoległe wykonywanie maksymalnie trzech niezależnych specjalistów.
- [x] Ograniczyć równoległość do agentów bez narzędzi i bez rekurencyjnej delegacji.
- [x] Zachować kolejność wyników, limity wejścia/wyjścia i bezpieczne błędy.
- [x] Potwierdzić nową ścieżkę pełnym CI na Windows, Linux i macOS dla kodowego SHA `4d023b1` (push i PR).
- [ ] Dodać trwały stan orkiestracji i niezależne limity/model routing per rola.


## Demo klienta — wersja polska

- [x] Dodać polskojęzyczną koncepcję strony lokalnej firmy.
- [x] Połączyć wersje PL/EN i skierować portfolio do wersji polskiej.
- [x] Dodać testy struktury, linków, responsywności, ujawnienia fikcyjnego charakteru i braku zewnętrznych zasobów.
- [ ] Przeprowadzić ręczny odbiór w przeglądarce na komputerze i telefonie użytkownika.


## Kontrola integracji GitHub — 2026-12-25

- [x] Usunąć zbędny workflow patch z tokenem zapisu.
- [x] Ograniczyć uprawnienia workflow release do joba publikującego.
- [x] Włączyć testy na push do master i PR-y kierowane do master.
- [ ] Potwierdzić wszystkie workflow ponownie na merge commit master (post-merge CI).


## Integracja master — 2026-12-25
PR #3 został scalony po PASS wszystkich trzech workflow dla dokładnego head PR. Pozostaje osobny odbiór CI na merge commicie master; zielone wyniki head PR nie są automatycznie przypisywane do merge SHA.


### Lokalny test procesu klienta — 2026-12-25
- [x] Dodać integracyjny test CRM → szkic oferty → zatwierdzenie → produkt → QA → ZIP v2 → przekazanie.
- [x] Sprawdzić historię zdarzeń CRM, status zadania i stan produktu po dostawie.
- [x] Utrzymać test bez sieci, wysyłania wiadomości, aktywacji płatności i danych prawdziwego klienta.


### Dostępność generatora — 2026-12-25
- [x] Skorygować kontrast CTA w motywach bold i friendly do minimum 4.5:1 względem białego tekstu.
- [x] Dodać wyraźny wskaźnik `:focus-visible` dla nawigacji klawiaturą.
- [x] Dodać parametryzowane testy wszystkich czterech motywów; ręczny audyt pozostaje otwarty.


### Integralność lokalnych odnośników demo — 2026-12-25
- [x] Sprawdzać lokalne cele plików i kotwic dla wersji PL, EN oraz portfolio.
- [x] Odrzucać lokalne odnośniki, których znormalizowana ścieżka wychodzi poza katalog `web/`.
- [ ] Nadal wymagany ręczny przegląd wizualny i klawiaturowy w przeglądarce na urządzeniu docelowym.


### Backup ZIP — nieprawidłowe Unicode i kolizje kanoniczne
- [x] Potwierdzić w pełnym CI odrzucanie lone surrogates i kolizji nazw NFC/NFD dla SHA `4d023b1` (pełne workflow push/PR).
- [ ] Po odbiorze kontynuować testy adversarialne archiwów (ZIP bombs, symlink/race, duplikaty i limity rozpakowywania).


### Backup ZIP — spójność tworzenia i odtwarzania
- [x] Współdzielić regułę NFC + casefold dla nazw wpisów podczas tworzenia i odtwarzania kopii.
- [x] Potwierdzić regresje case-only i NFC/NFD pełnym CI dla kodowego SHA `4d023b1` (pełne workflow push/PR).


### Product Factory ZIP — normalizacja Unicode
- [x] Wyrównać walidację nazw manifestu i ZIP v2 z regułą NFC + casefold.
- [x] Potwierdzić regresje NFC/NFD i lone surrogate pełnym CI dla kodowego SHA `4d023b1` (pełne workflow push/PR).


### Cloud authentication throttling
- [x] Zablokować wypieranie aktywnych liczników przy osiągnięciu limitu kluczy.
- [x] Potwierdzić testy regresyjne i pełne CI na HEAD `33b29f1a` (Astra tests, macOS, Windows installer; push i PR).
- [ ] Przed publicznym wdrożeniem skonfigurować współdzielony limiter na zaufanej krawędzi; obecny limiter jest procesowy.


### Cloud authentication hardening — 2026-12-26
- [x] Prevent active rate-limit bucket eviction at key-capacity exhaustion.
- [x] Enforce independent account and source-IP budgets to prevent single-dimension rotation bypass.
- [x] Add regression tests for account rotation and IP rotation.
- [x] Verify code SHA `457013f` across Linux/Windows/macOS, PostgreSQL integration, package smoke and dependency audit (all six push/PR workflows PASS).
- [ ] Before public multi-instance hosting, configure and test a trusted shared edge limiter and proxy trust boundary.


## Weryfikacja dokumentacyjna — 2026-12-26

- [x] Skorygować bieżący SHA i wyniki CI w sekcji stanu; wcześniejszy wpis `fcb4508c` nie jest już opisywany jako HEAD.
- [x] Potwierdzić pełnym CI testy Product Factory assets, równoległej orkiestracji i cloud authentication na dokładnym kodowym HEAD `33b29f1a` (kod bez zmian względem `fcb4508c`).
- [ ] Ręczny odbiór przeglądarkowy, czyste środowisko i odbiór na fizycznym PC nadal wymagają urządzenia użytkownika.


### Lokalna weryfikacja dokładnego źródła CI — 2026-12-26
- [x] Pobrać artefakt `astra-source-audit` z workflow `51867089746`, rozpakować źródło z dokładnego workflow SHA `33b29f1a` i uruchomić pełny zestaw lokalnie: **1033 passed, 9 skipped, 0 failed**.
- [x] `python -m compileall -q .`, składnia wszystkich skryptów Bash i dwóch plików JavaScript (`node --check`) — PASS.
- [ ] Ręczny odbiór przeglądarkowy, test na czystym środowisku i odbiór na fizycznym PC pozostają otwarte.


### Product Factory — ograniczenia kosztu skanowania assets
- [x] Ograniczyć liczbę katalogów assets do 512 (wraz z katalogiem głównym) i głębokość do 16 poziomów w generatorze paczek oraz podglądzie assets.
- [x] Dodać regresje dla nadmiernej liczby pustych katalogów i zbyt głębokich drzew; testy lokalne 4/4 PASS, pełny zestaw 1037 PASS, 9 SKIPPED.
- [x] Potwierdzić pełne CI dla kodowego SHA `457013f` (sześć workflowów push/PR PASS).


### Product Factory ZIP — adversarial compression and entry types
- [x] Dodać regresje ZIP v2 dla payloadu o wysokim współczynniku kompresji, nieobsługiwanej kompresji i symlink entry.
- [x] Potwierdzić lokalnie pełny zestaw **1040 PASS, 9 SKIPPED, 0 FAIL** na kopii roboczej z limitami drzewa assets i nowymi testami ZIP.
- [x] Potwierdzić pełne CI dla kodowego SHA `457013f` (sześć workflowów push/PR PASS).


### Automatyczny audyt driftu katalogu modułów
- [x] Dodać `scripts/check_module_catalog.py`, który porównuje klucze, statusy i podsumowanie dokumentacji z `core/module_catalog.py`.
- [x] Dodać testy zgodności i wykrywania rozbieżności; lokalny pełny zestaw **1042 PASS, 9 SKIPPED**.
- [x] Potwierdzić CI dla kodowego SHA `457013f` (sześć workflowów push/PR PASS).

- [x] Zweryfikować kod wyjścia CLI audytu driftu: poprawny katalog kończy się sukcesem, a celowo zmieniony status zwraca kod 1 i diagnostykę.


### Product Factory — twardy limit wpisów katalogowych
- [x] Ograniczyć łączną liczbę wpisów katalogowych assets do 640 przed sortowaniem i alokacją pełnej listy; limit obejmuje pliki i katalogi.
- [x] Dodać regresje dla listowania assets i tworzenia ZIP; pełny zestaw lokalny **1045 PASS, 9 SKIPPED**.
- [x] Potwierdzić pełne CI dla kodowego SHA `457013f` (sześć workflowów push/PR PASS).


### Odbiór dokładnego kodowego SHA `457013f` — 2026-12-26
- [x] Pełny zestaw z artefaktu `astra-source-audit`: **1045 PASS, 9 SKIPPED, 0 FAIL**.
- [x] CI push i PR: Astra tests, macOS compatibility i Windows installer — wszystkie sześć runów PASS.
- [x] PostgreSQL 16 integration, demo ZIP generation/verification, Windows installer smoke test i macOS Python 3.12/3.13 — PASS.
- [x] Pobrać wygenerowany artefakt demo i niezależnie zweryfikować wewnętrzny ZIP v2 przez `verify_delivery_zip`: `passed: true`, 1 plik HTML + manifest.
- [ ] Ręczny odbiór przeglądarkowy i na fizycznym PC pozostają otwarte; narzędzie zdalnego pulpitu nie jest dostępne w bieżącym kanale, a Chromium w sandboxie blokuje nawigację.


### Product Factory — pozostałe ryzyko TOCTOU
- [ ] Zastąpić ścieżkowe przechodzenie po katalogach bezpiecznym descriptor-relative traversal na POSIX i równoważnym mechanizmem reparse-point na Windows; dodać deterministyczne testy podmiany katalogu między stat i open.
- [ ] Nie oznaczać ochrony symlinków jako pełnej ochrony przed race dopóki powyższe testy nie przejdą.


### Product Factory — descriptor-relative traversal TOCTOU
- [x] Wdrożyć descriptor-relative traversal na wspieranych POSIX: przypięte deskryptory workspace/products/product/assets, `O_NOFOLLOW`, kontrola inode/dev po otwarciu katalogu i odczyt pliku względem przypiętego katalogu.
- [x] Dodać deterministyczne testy podmiany katalogu na symlink, pliku na symlink i katalogu na inny katalog pomiędzy stat i open.
- [x] Wdrożyć ochronę opartą o uchwyty/reparse-point na Windows i deterministyczny test rename race (CI SHA `1db3bff0bcd3422dd0960a08a69247ece20985e4` — PASS).
- [x] Potwierdzić Windows handle-relative traversal i rename-race testami na Windows Python 3.12/3.13; szersze adversarial ZIP/auth pozostają osobnym otwartym zakresem.


## Audyt wznowienia — 2026-12-26

- Dokładny artefakt źródłowy branch HEAD `57f9832371f21bbc8ab9c3c7562297ef428c63dc`: lokalnie **1050 passed, 9 skipped, 0 failed**; compileall, skrypty Bash, JavaScript i `scripts/check_module_catalog.py` — PASS.
- Demo Product Factory zbudowane lokalnie i zweryfikowane: ZIP 1646 B, `verified: true`, CRC PASS.
- Push CI dla SHA `57f9832`: Astra tests (Linux/Windows Python 3.12/3.13), PostgreSQL integration, source bundle, demo package i Windows installer verify/build/install/run/uninstall — PASS. PR checks dla Astra tests, macOS compatibility i Windows installer — PASS. MacOS push workflow pozostawał pending w chwili audytu.
- POSIX asset traversal używa przypiętych deskryptorów katalogów i `O_NOFOLLOW`; Windows nadal ma ścieżkę kompatybilności i nie ma równoważnego zabezpieczenia przed podmianą katalogu nadrzędnego.
- Otwarta kolejka: zewnętrzny PayPal Sandbox E2E, trwałe delegacje agentów, pełny generator aplikacji/sklepów, równoważne Windows reparse-point/TOCTOU, przeglądarkowe/desktop E2E, produkcyjny restore/rollback, ręczny odbiór PC i Cloud/legal readiness. Brak zgody na Live payments, produkcyjne wdrożenie i merge.


## PayPal Sandbox adapter — implementacja kodowa

- [x] Dodać standard-library OAuth client-credentials i PayPal Orders v2 z idempotency key.
- [x] Dodać idempotentne capture po powrocie z PayPal, autoryzację właściciela zamówienia i weryfikację kwoty/odniesienia do zamówienia.
- [x] Wymusić Sandbox jako domyślne środowisko i blokować Live bez jawnej flagi.
- [x] Zweryfikować webhook przez oficjalny PayPal verify-webhook-signature endpoint; nie ufać lokalnie pobieranym certyfikatom.
- [x] Rozliczać wyłącznie capture COMPLETED w PLN z dokładną kwotą, UUID payment request i powiązanym PayPal order ID.
- [x] Dodać migrację PostgreSQL, unikalne identyfikatory PayPal i atomowy zapis eventu/ledger/order.
- [x] Dodać testy mocked OAuth, idempotencji, capture, tenant isolation, walidacji URL/kwoty/waluty, webhooków, awarii i redirectów.
- [x] Uruchomić testy CI na końcowym SHA ca82a827 — wszystkie wymagane workflow push i PR PASS; Linux/Windows/macOS oraz PostgreSQL integration zaliczone.
- [ ] Wykonać zewnętrzny Sandbox E2E po uzyskaniu prywatnych danych Sandbox i zatwierdzeniu konfiguracji środowiska.
- [ ] Nie aktywować Live, nie wykonywać transakcji i nie wdrażać Cloud bez osobnej zgody.


## Trwała orkiestracja agentów — lokalny stan i wznowienie

- [x] Zapisywać lokalnie identyfikator uruchomienia, tryb, role, treść zadania, skrót SHA-256, statusy i wyniki.
- [x] Ograniczyć rozmiary zadań/wyników, liczbę przechowywanych uruchomień i uprawnienia pliku bazy.
- [x] Dodać CLI /orchestrations oraz /orchestration-resume.
- [x] Ograniczyć wznowienie do ról bez narzędzi workspace i dodać godzinny lease przeciw równoległemu retry.
- [x] Dodać checkpointy per rola, zachowywać ukończone wyniki i wznawiać tylko niedokończone role.
- [x] Odnawiać godzinny lease heartbeatem co 60 sekund oraz przy rozpoczęciu/zakończeniu kroku.
- [ ] Testować idempotencję każdego przyszłego handlera ze skutkami zewnętrznymi.


## Finalny odbiór kodu — SHA ca82a827

- [x] Astra tests: Linux Python 3.12/3.13 PASS.
- [x] Astra tests: Windows Python 3.12/3.13 PASS.
- [x] Astra tests: macOS Python 3.12/3.13 PASS.
- [x] PostgreSQL 16 integration PASS.
- [x] Windows installer build, smoke test i kontrola bezpieczeństwa deinstalacji PASS.
- [x] Wheel/CLI/worker package smoke PASS.
- [x] Demo Product Factory ZIP independently inspected.
- [ ] Zewnętrzny PayPal Sandbox E2E — brak prywatnych danych Sandbox i zatwierdzonego Cloud deploymentu.
- [ ] Fizyczny odbiór PC, Cloud production, Windows reparse-point/TOCTOU i pozostałe pełne generator/desktop E2E — nadal otwarte.


## Windows Product Factory hardening — odbiór 2026-12-26

- [x] Otwierać zaufany workspace i katalog produktu przez uchwyty katalogów, odrzucać reparse point na korzeniu.
- [x] Otwierać pliki przez CreateFileW z FILE_FLAG_OPEN_REPARSE_POINT i FILE_FLAG_SEQUENTIAL_SCAN.
- [x] Weryfikować rzeczywistą ścieżkę pliku względem przypiętego katalogu produktu i workspace przed oraz po odczycie.
- [x] Porównywać file identity, rozmiar, atrybuty i czas modyfikacji przed/po odczycie; nie współdzielić uchwytu z zapisującymi procesami.
- [x] Testy Windows dla final file symlink, parent directory symlink, product-root reparse point, directory reparse point i zwykłego pliku — PASS.
- [x] Zastąpić path-based scandir natywną enumeracją FileIdBothDirectoryInfo na przypiętych uchwytach; test junction dodany; Windows CI PASS dla SHA `491b3ce`.


## 2026-12-26 — Checkpointy orkiestracji i hardlinki Product Factory

- [x] Zapisywać każdy ukończony krok agenta do SQLite i wznawiać tylko role bez checkpointu.
- [x] Odnawiać lease uruchomienia co 60 sekund oraz przy zmianie statusu kroku.
- [x] Odrzucać wielokrotnie dowiązane pliki w czytnikach POSIX i Windows.
- [x] Potwierdzić Windows CI i wszystkie workflow push/PR dla kodowego SHA `491b3ce` — PASS (2026-12-26).


## Windows handle-relative directory enumeration — 2026-12-26

- [x] Enumerować wpisy katalogu przez GetFileInformationByHandleEx (FileIdBothDirectoryRestartInfo/FileIdBothDirectoryInfo), bez path-based scandir.
- [x] Przypinać uchwyty katalogów bez FILE_SHARE_DELETE, sprawdzać final path dla każdego podkatalogu i odrzucać reparse-point/device entries.
- [x] Zachować limity głębokości, liczby wpisów, długości ścieżki i rozmiaru pliku; dodać test Windows junction escape.
- [x] Potwierdzić natywną enumerację w Windows CI — PASS dla SHA `491b3ce` (Astra tests push/PR i Windows installer push/PR).


## Workspace path guard — 2026-12-26

- [x] Rozszerzyć resolve_confined_path o odrzucanie Windows junction components.
- [x] Dodać Windows-only test tworzący prawdziwy junction i sprawdzający blokadę dostępu.
- [x] Potwierdzić Windows 3.12/3.13 CI dla tego testu — PASS dla SHA `491b3ce`.


## Odbiór Windows junction path guard — 2026-12-26

- [x] Test rzeczywistego Windows junction escape w `resolve_confined_path` — PASS w Windows Python 3.12 i 3.13 CI.
- [x] Astra tests push run `52014518225` i PR run `52014522207` — PASS.
- [x] Astra macOS compatibility push run `52014518226` i PR run `52014522237` — PASS.
- [x] Astra Windows installer push run `52014518299` i PR run `52014522304` — PASS.
- [x] PostgreSQL/cloud integration i demo package job w Astra tests — PASS.
- Kodowy SHA odbioru: `491b3ceba0ad5a2d2119b12b2a9ef00f4fc590b9`. Późniejsze zmiany w tej sesji dotyczą wyłącznie dokumentacji.


## Kolejka wznowienia — 2026-12-26

- [x] Potwierdzić aktualny HEAD `1e9503d782bc87ee8db52dd50d9b0b91f5a6e8a3` na `work/pc-first-no-model`.
- [x] Potwierdzić Astra tests, macOS compatibility i Windows installer dla aktualnego HEAD — wszystkie PASS.
- [x] Odbiór Windows junction guard i natywnej enumeracji katalogów przez przypięte uchwyty w CI.
- [ ] Przeprowadzić audyt generatora Product Factory i kontraktów istniejących szablonów.
- [ ] Zaimplementować deterministyczne generowanie statycznej aplikacji z manifestem, bezpiecznym renderowaniem i testami golden/adversarial.
- [ ] Zweryfikować pełne CI na końcowym SHA przed zaliczeniem bloku.
- [ ] Pełny generator sklepów/aplikacji pozostaje osobną luką do czasu jawnego pokrycia funkcji i testów.


## Product Factory — deterministyczny generator aplikacji statycznych (2026-12-26)

- [x] Zdefiniować zamknięty manifest schema v1 z limitami pól, stron, sekcji, list, tekstu i rozmiaru.
- [x] Dodać deterministyczny renderer HTML z escapowaniem treści, lokalnymi motywami, nawigacją kotwicową i bez JavaScript/formularzy/zasobów zewnętrznych.
- [x] Dodać manifest aplikacji z SHA-256 specyfikacji i HTML oraz dołączyć go do ZIP v2 przez katalog assets.
- [x] Zintegrować generator z cyklem BusinessPipeline i kontrolą QA istniejącego statycznego HTML.
- [x] Dodać testy deterministyczności, walidacji/adversarial, QA HTML i pełnego procesu ZIP v2.
- [x] Potwierdzić pełne CI Linux/Windows/macOS i PostgreSQL na końcowym kodowym SHA `c521c5ad25db2a0fa6bf0f3cc76b18631c56c5bd` (push i PR: Astra tests, macOS compatibility, Windows installer — PASS).
- [ ] Browser E2E i ręczny odbiór responsywności na docelowym PC pozostają wymagane.
- [ ] Backend aplikacji, konta, baza danych runtime, integracje i pełny sklep z płatnościami pozostają poza tym statycznym generatorem.


## Product Factory — CLI i demo statycznej aplikacji (2026-12-26)

- [x] Udostępnić `/product-application` w CLI z odczytem manifestu przez workspace FileManager, limitem 64 KiB i ochroną ścieżek.
- [x] Rozszerzyć demo klienta, aby korzystało z nowego generatora 2-widokowej aplikacji i zawierało manifest SHA-256 w ZIP v2.
- [x] Dodać testy CLI: poprawny przebieg, traversal i limit rozmiaru; dodać test artefaktu demo z manifestem aplikacji.
- [x] Udokumentować kontrakt manifestu i ograniczenia generatora.
- [x] Potwierdzić pełne CI na końcowym SHA `c521c5ad25db2a0fa6bf0f3cc76b18631c56c5bd` po integracji CLI/demo; testy Linux/Windows/macOS, PostgreSQL, demo ZIP i Windows installer — PASS.
- [ ] Ręczny przegląd wizualny i responsywności nadal wymaga przeglądarki/urządzenia użytkownika.


## CRM — lokalny rejestr decyzji i rewizji zakresu (2026-12-26)

- [x] Wymagać dokładnego potwierdzenia `APPROVE`/`REJECT` w warstwie domenowej.
- [x] Zapisywać w jednej transakcji decyzję, aktora, migawkę SHA-256 oferty/zakresu i zdarzenie CRM.
- [x] Weryfikować migawkę przed użyciem zatwierdzonej oferty; wykrywać zmianę zakresu, deliverables, ceny, waluty i lead_id.
- [x] Blokować UPDATE/DELETE tabel decyzji i rewizji triggerami SQLite.
- [x] Tworzyć nowy szkic rewizji wyłącznie na podstawie zweryfikowanej zatwierdzonej oferty; nigdy nie nadpisywać poprzedniego zakresu.
- [x] Dodać testy concurrency, append-only, tamper detection, błędnego Unicode i pełnego procesu.
- [x] Potwierdzić pełne CI push/PR na `c521c5ad25db2a0fa6bf0f3cc76b18631c56c5bd` — PASS na Linux/Windows/macOS Python 3.12/3.13.
- [ ] Zewnętrzna akceptacja klienta i podpis nadal wymagają osobnego procesu; lokalny rejestr nie jest podpisem elektronicznym.


## Windows asset traversal race acceptance — 2026-12-26

- [x] Potwierdzić, że otwarty uchwyt katalogu bez FILE_SHARE_DELETE blokuje próbę rename katalogu nadrzędnego podczas odczytu assets.
- [x] Potwierdzić test na Windows Python 3.12 i 3.13 oraz pełne push/PR workflow — PASS dla SHA `1db3bff0bcd3422dd0960a08a69247ece20985e4`.
- [ ] Kontynuować szerszy adversarial audit archiwów ZIP, extraction i auth/session; ten test nie zastępuje pełnego audytu bezpieczeństwa.


## 2026-12-27 — Checkpoint wznowienia: backup/restore i CI

- [x] Potwierdzić aktualny HEAD `76fa78763d916e875de7b48e80a8034200b10a92` na `work/pc-first-no-model` oraz stan PR #4 (OPEN, bez merge).
- [x] Przejrzeć dodane testy backup/restore: nieportable Windows paths, kolizje case-fold, prywatne uprawnienia, symlinki i pliki specjalne.
- [ ] Zaliczyć pełne CI dla dokładnego SHA `76fa78763d916e875de7b48e80a8034200b10a92`: Astra tests, macOS compatibility i Windows installer push/PR pozostawały w toku podczas audytu.
- [ ] Wykonać rzeczywisty, odizolowany restore drill na docelowym PC oraz udokumentować RPO/RTO; nie utożsamiać testu jednostkowego z odbiorem operacyjnym.
- [ ] Kontynuować dynamiczny backend/sklep, browser/desktop E2E, adversarial security review, PayPal Sandbox E2E po autoryzacji oraz Cloud/legal readiness.

Uwaga: ostatni blok dodaje testy i dokumentację; nie jest dowodem ukończenia całej Astry ani gotowości do produkcji.


## Agent Planner — input boundary hardening (2026-12-27)

- [x] Reject non-string, blank, malformed Unicode and oversized planning tasks before prompt construction.
- [x] Normalize accepted input and cap it at 255 KiB to preserve BaseAgent's 256 KiB request boundary.
- [ ] Confirm regression tests and full cross-platform CI on the resulting SHA.


## Planner input validation — 2026-12-27

- [x] Reject non-text planner inputs before prompt construction.
- [x] Reject empty/whitespace-only tasks.
- [x] Reject malformed UTF-8 Unicode and inputs exceeding 255 KiB.
- [x] Normalize task whitespace and preserve the BaseAgent 256 KiB request bound.
- [ ] Run and verify all required GitHub Actions workflows on the exact branch head after this change.
- [ ] Continue the remaining product acceptance gates; this hardening is a narrow input-boundary fix, not completion of the full Astra project.


## Cloud request lifecycle hardening — 2026-12-27

- [x] Make authenticated order listing read-only; worker execution no longer occurs as a side effect of GET /api/cloud/orders.
- [x] Validate the public HTTPS checkout base URL before creating a PayPal payment-request record.
- [x] Add regression coverage for read-only listing and the invalid-configuration no-orphan-request path.
- [ ] Verify the complete Linux/Windows/macOS and installer CI matrix on the exact code head.
- [ ] Continue remaining browser/desktop E2E, manual restore/rollback, external PayPal Sandbox, independent security/privacy review and Cloud/legal acceptance gates.


## Static application CTA destination hardening — 2026-12-27

- [x] Restrict external CTA URLs to HTTPS with valid public DNS/IP destinations and default port only.
- [x] Reject localhost/local/internal/LAN names and literal non-global IP destinations.
- [x] Add adversarial tests for local/private destinations and non-standard ports.
- [x] Document the DNS-resolution limitation.
- [ ] Verify the complete Linux/Windows/macOS and installer CI matrix on the exact combined code head.


## Durable orchestration resource bounds — 2026-12-27

- [x] Enforce a database-serialized cap of 16 simultaneously active orchestration runs across local processes.
- [x] Add regression coverage for admission overflow and slot reuse.
- [x] Document the resource bound and transactional admission behavior.
- [ ] Verify the full cross-platform CI matrix on the combined code head.

- [x] Verify concurrent callers cannot race past the active-run admission limit.


- [x] Apply the active-run cap to resume/retry operations as well as new runs.
- [x] Reclaim expired leases into failed/resumable state before admitting new work.
- [ ] Verify the full cross-platform CI matrix on the exact combined head.


## Cloud order status integrity — 2026-12-27

- [x] Enforce row-locked order status transitions and reject skipped/terminal-state changes.
- [x] Make same-state status retries idempotent.
- [x] Add PostgreSQL integration coverage for valid and invalid transitions.
- [ ] Verify the complete Linux/Windows/macOS and PostgreSQL CI matrix on the exact combined head.

- [x] Align the Cloud admin panel status selector with the server-side transition graph; hide edits for terminal states.


## Cloud/agent hardening — CI acceptance checkpoint

- [x] Linux Python 3.12/3.13 suite: 1138 passed, 20 skipped per version.
- [x] Windows Python 3.12/3.13 suite: 1116 passed, 42 skipped per version.
- [x] macOS Python 3.12/3.13 suite: 1133 passed, 25 skipped per version.
- [x] PostgreSQL/cloud integration: 12 passed.
- [x] Package smoke tests and dependency audit: pass; no known vulnerabilities reported.
- [x] Windows installer build, checksum, install/start/uninstall and user-data preservation: pass.
- [x] Customer demo package generation: pass.
- [x] Acceptance applies to source checkpoint e25a8be9540846a17ee9eb407115b4bf890f25c6.

### Publiczny formularz leadów — izolacja limitu (2026-12-27)
- [x] Oddzielić limit formularza od globalnego limitu syntetycznego konta.
- [x] Ograniczyć publiczne zgłoszenia do 10 prób na 15 minut na adres źródłowy IP, z twardym limitem liczby kluczy.
- [x] Dodać regresję potwierdzającą, że wyczerpanie limitu przez jeden adres nie blokuje innego odwiedzającego.
- [ ] Potwierdzić końcowy kod i test przez Astra tests, macOS compatibility oraz Windows installer CI.

- [x] Kanonikalizować IPv4/IPv6 i bezpiecznie obsłużyć brakujący lub błędny `REMOTE_ADDR`.
- [ ] Dla wielu instancji wdrożyć wspólny limiter na zaufanym edge/proxy; limiter aplikacyjny jest per-process.


### Cloud session parsing hardening — 2026-12-27
- [x] Wymusić dokładny format tokenu sesji i CSRF (43 znaki base64url) przed hashowaniem i odczytem sesji.
- [x] Dodać regresje dla wejść Unicode, złej długości i brakującego CSRF.
- [ ] Potwierdzić nowy kod pełnym CI na końcowym SHA.


### Cloud source-IP normalization — 2026-12-27
- [x] Ujednolicić kanonikalizację REMOTE_ADDR w limiterach logowania/rejestracji i publicznych leadów.
- [x] Zablokować obejście budżetu IP przez alternatywne zapisy IPv6 i IPv4-mapped IPv6.
- [x] Dodać testy dla błędnego/brakującego adresu peer.
- [ ] Potwierdzić nowy kod pełnym CI na końcowym SHA.


### Korekta harnessu testowego Cloud — 2026-12-27
- [x] Uzupełnić brakujący import token_hash w regresjach CSRF.
- [ ] Ponowić pełne CI i zaakceptować blok dopiero po PASS.


## Odbiór aktualnego HEAD — 2026-12-27

- [x] Dokładny HEAD `0dc9c2b9c4f086402295a053eee961dccc294b4d`: Astra tests, macOS compatibility i Windows installer — wszystkie trzy workflow zakończone sukcesem (runy 52091189255, 52091189251, 52091189262).
- [x] Potwierdzić, że otwarty PR #4 nie został scalony i że prace pozostają na `work/pc-first-no-model`.
- [ ] Ręczny odbiór desktopu, instalacji, restartu i przeglądarki na docelowym komputerze.
- [ ] Wykonać backup/restore/rollback drill i udokumentować RPO/RTO.
- [ ] Przeprowadzić live cloud verification na zatwierdzonym koncie, z trwałym storage, monitoringiem i kontrolą kosztów.
- [ ] Wdrożyć wspólny limiter na zaufanym edge/proxy przed skalowaniem do wielu instancji.
- [ ] Zakończyć niezależny audyt bezpieczeństwa, prywatności i zgodności prawnej przed przyjmowaniem prawdziwych danych.
- [ ] Dokończyć otwarte pozycje funkcjonalne z priorytetów 1–8; nie utożsamiać zielonego CI z ukończeniem całego produktu.

Aktualny kod ma zielony zestaw wymaganych workflow, ale produkt nie jest gotowy do publicznego przyjmowania danych klientów ani do deklaracji 100% ukończenia. Pozycje wymagające fizycznego urządzenia, danych właściciela, zatwierdzonego konta lub decyzji prawnej pozostają bramkami zewnętrznymi.


### Statyczny HTML — publiczne cele nawigacji (2026-12-27)
- [x] Ujednolicić politykę URL inspektora HTML z walidatorem CTA generatora statycznych aplikacji.
- [x] Odrzucać hosty lokalne/prywatne, nieglobalne IPv4/IPv6, nieprawidłowe hosty DNS i porty inne niż 443.
- [x] Zachować kotwice lokalne i zewnętrzną nawigację do publicznych HTTPS.
- [x] Dodać regresje pozytywne i negatywne oraz udokumentować brak DNS resolution.
- [x] Potwierdzić pełne CI dla kodowego SHA `1b1102eb192bc063480f18c8826b3c1f03dcab77` (Astra tests, macOS compatibility, Windows installer — PASS).


### Static HTML navigation URL test harness — 2026-12-27
- [x] Naprawić błąd importu `pytest` uniemożliwiający kolekcję parametryzowanych testów URL.
- [ ] Potwierdzić Astra tests, macOS compatibility i Windows installer dla poprawionego SHA.
- [ ] Po pełnym PASS kontynuować kolejkę testów bezpieczeństwa statycznych artefaktów.


### Cloud public-origin hardening — 2026-12-27
- [x] Współdzielić walidator publicznego originu dla `ASTRA_ALLOWED_ORIGIN` i `ASTRA_PUBLIC_BASE_URL`.
- [x] Odrzucać localhost, prywatne/nieglobalne IP, błędne DNS, userinfo, ścieżki, query, fragmenty i porty inne niż 443.
- [x] Dodać regresje pozytywne i negatywne; walidacja nie wykonuje DNS resolution.
- [ ] Potwierdzić dokładny SHA pełnym CI na Linux, Windows, macOS i Windows installer.


### Odbiór Cloud public-origin hardening — 2026-12-27
- [x] Astra tests: Linux/Windows Python 3.12/3.13 — PASS; PostgreSQL/cloud integration — PASS; demo package — PASS.
- [x] macOS compatibility Python 3.12/3.13 — PASS.
- [x] Windows installer build, install/start/uninstall smoke-test i zachowanie danych użytkownika — PASS.
- [x] Dependency audit: brak zgłoszonych znanych podatności (lokalny pakiet Astra nie jest w PyPI).


## PayPal webhook settlement — explicit request binding (2026-12-27)

- [x] Validate a payment-request UUID when the verified capture event supplies `custom_id` or `invoice_id`; preserve provider-compatible events where both optional fields are absent.
- [x] Reject conflicting identifiers when both fields are present.
- [x] Add regression coverage for malformed, conflicting, invoice_id-only and absent references.
- [ ] Accept this hardening only after full Linux/Windows/macOS and Windows-installer CI passes on the exact commit.
- [ ] External PayPal Sandbox E2E remains a separate owner-authorized acceptance gate.


## PayPal settlement retry integrity (2026-12-27)

- [x] Preserve the provider-compatible path for verified events without optional custom_id.
- [x] Validate any supplied payment-request reference and reject conflicting custom_id/invoice_id.
- [x] Reject a different capture ID when a payment request is already settled; preserve exact duplicate delivery.
- [x] Add parser and PostgreSQL regression tests.
- [ ] Verify all cross-platform CI workflows on the exact resulting commit.


## Local finance ledger replay integrity (2026-12-27)

- [x] Compare normalized order, amount, currency and payment identity before treating reused provider identifiers as duplicates.
- [x] Reject conflicting replays for both provider event IDs and payment IDs.
- [x] Add regression coverage proving no extra ledger income is recorded.
- [ ] Verify the change through the full CI matrix on the exact branch head.


## Legacy Stripe settlement replay integrity (2026-12-27)

- [x] Compare the stored Checkout Session and PaymentIntent on settled-request retries.
- [x] Verify amount and currency before treating the replay as idempotent.
- [x] Add PostgreSQL regression coverage for a conflicting PaymentIntent.
- [ ] Verify the exact resulting SHA through the full CI matrix.


## Browser and provider URL parser edge cases (2026-12-27)

- [x] Normalize malformed URL port, IPv6 authority and IDNA parsing errors in browser policy.
- [x] Revalidate PayPal approval URLs at the persistence boundary and reject malformed/non-default ports and user-info.
- [x] Add unit and PostgreSQL regression cases.
- [ ] Verify full CI for the exact branch head.


## Cloud authentication KDF hardening (2026-12-27)

- [x] Bound password verification input to the registration contract before PBKDF2.
- [x] Equalize the expensive verification path for unknown accounts with a non-secret dummy hash.
- [x] Add unit and login-path regression coverage.
- [ ] Verify the exact resulting SHA through all CI workflows.


## 18 równoległych strumieni realizacji — 2026-12-27

Szczegółowy tracker 54 podetapów znajduje się w [WORKSTREAMS_18.md](WORKSTREAMS_18.md). Każdy z 18 strumieni wymaga audytu, implementacji z testami oraz integracji/dokumentacji/CI. Wstępne mapowanie 18/18 zakończone; implementacje są w toku. Nie podnosić statusu ukończenia przed odbiorem trzeciego podetapu.


## SQLite symlink coverage and URL hostname consistency — 2026-12-27

- [x] Add pre-resolution direct-symlink checks to seven remaining local SQLite persistence entry points.
- [x] Expand database-path regression coverage to 18 entry points (including existing EventBus and AgentRunStore guards).
- [x] Align cloud origin, SecurityPolicy allowlist and static HTML DNS-label validation.
- [ ] Verify exact resulting SHA through Astra, macOS and Windows installer workflows.


## Remote model endpoint egress hardening — 2026-12-27

- [x] Reject private/local IPs and local DNS suffixes in `AI_BASE_URL`.
- [x] Require syntactically valid DNS labels and HTTPS port 443.
- [x] Add regression coverage and document the DNS-rebinding/egress boundary.
- [ ] Verify exact resulting SHA through Astra, macOS and Windows installer workflows.


## Static CTA and localdomain consistency — 2026-12-27

- [x] Align legacy BusinessPipeline and v2 static-application CTA URL checks with final HTML QA.
- [x] Reject `localhost.localdomain` and `.localdomain` aliases across URL validators.
- [x] Add adversarial tests for local/private destinations, malformed DNS labels and non-default ports.
- [ ] Verify exact resulting SHA through Astra, macOS and Windows installer workflows.


## Payment checkout return URL validation — 2026-12-27

- [x] Add shared public HTTPS URL validator for payment return destinations.
- [x] Apply it to PayPal and Stripe success/cancel URLs before network access.
- [x] Add unit and adapter regressions for local/private destinations, malformed DNS and custom ports.
- [ ] Verify exact resulting SHA through Astra, macOS and Windows installer workflows.


## Payment return URL hardening

- [x] Add a shared public HTTPS URL policy for PayPal and Stripe return/cancel URLs.
- [x] Cover private/local IPs, local DNS aliases, malformed hosts, credentials, fragments and non-default ports.
- [ ] Verify exact commit on Linux, Windows, macOS and Cloud integration workflows.


## Browser network destination policy

- [x] Reject local/special-use DNS suffixes in configured browser allowlists and target URLs.
- [x] Add adversarial tests for localdomain, mDNS, internal, LAN and home.arpa aliases.
- [ ] Verify on all supported CI platforms.


## Payment URL destination hardening — 2026-12-27
- [x] Add shared public HTTPS URL validator for payment navigation.
- [x] Validate PayPal and Stripe return/cancel destinations before provider requests.
- [x] Validate provider-returned checkout/approval URLs before exposing them.
- [x] Add adversarial tests for local/private destinations and malformed URL forms.
- [ ] Verify all workflows for the exact resulting SHA.


## Cloud worker lease fencing — 2026-12-27
- [x] Generate a fresh opaque claim token per job acquisition using the existing lease_owner field.
- [x] Require that token for completion/failure; update the worker to carry it through.
- [x] Add a PostgreSQL regression for same-worker reclaim and stale-token rejection.
- [ ] Verify PostgreSQL integration and all platform workflows for the exact final SHA.


## Browser URL parsing hardening — 2026-12-27
- [x] Reject whitespace, control/DEL characters and backslashes before URL parsing.
- [x] Add adversarial URL parser regression cases.
- [ ] Verify full platform CI for the exact resulting SHA.

- [x] Require syntactically valid public DNS suffixes (minimum two characters) and validate the helper's length bound.


## Agent orchestration lease fencing — 2026-12-27
- [x] Add an opaque token to each durable orchestration run with an additive SQLite migration.
- [x] Bind heartbeat, checkpoint, finish and failure writes to the current unexpired token.
- [x] Rotate the token on resume and add stale-worker regression tests.
- [ ] Verify SQLite migration, orchestration tests and all platform CI for the exact SHA.



## Blok A — 2026-12-28

- [x] Ujednolicić walidację sekretów PayPal, Stripe i webhooków przez EnvironmentSecretProvider.
- [x] Dodać regresje control-character oraz deterministyczną redakcję nakładających się sekretów.
- [x] Uruchomić pełny zestaw lokalny: 1 354 passed, 20 skipped.
- [x] Wykonać lokalny SQLite/workspace backup-restore drill.
- [~] Odebrać Astra tests, macOS compatibility i Windows installer dla SHA `c57edc51` — CI uruchomione, wyniki oczekują.
- [ ] Kontynuować cross-tenant API, multi-instance rate limiting, pełny adversarial sandbox i orkiestrację z timeoutami/anulowaniem.



## Cloud isolation follow-up — 2026-12-28

- [x] Add a PostgreSQL regression for cross-tenant PayPal capture lookup and order-list isolation.
- [~] Await execution in Cloud/PostgreSQL CI; local DATABASE_URL is unavailable.
- [x] Implement customer/admin message API with CSRF, rate limiting, bounded payload and order ownership checks.
- [~] Execute cross-tenant message E2E in PostgreSQL CI; desktop/web UI and notifications remain open.
- [ ] Replace or augment process-local Cloud rate limiting with a shared multi-instance backend and concurrency tests.



## Orchestration validation — 2026-12-28

- [x] Verify bounded three-role preflight and tool-free specialist-only parallel execution.
- [x] Add concurrency and invalid-role regressions.
- [~] Resume/checkpoint paths are covered; timeout/cancellation and per-role budgets remain open.
- [~] Full local suite: 1,358 passed, 22 skipped; final cross-platform CI awaits.



## Shared Cloud rate limiting — 2026-12-28

- [x] Add PostgreSQL-backed fixed-window counters shared across CloudStore instances.
- [x] Hash account/IP identifiers before persistence and fail closed on database errors.
- [x] Keep local bounded sliding-window limiters as defense in depth.
- [~] Two-instance PostgreSQL regression added; Cloud CI pending.



## Blok B — testy bezpieczeństwa i integracji (2026-12-28)

- [x] Dodać regresję login/logout z unikalną sesją i CSRF dla każdego logowania; logout unieważnia wyłącznie wybraną sesję.
- [x] Odrzucać zduplikowane klucze JSON na każdym poziomie zagnieżdżenia.
- [x] Dodać współbieżny test alokacji Treasury i property-style test zachowania wszystkich groszy.
- [x] Potwierdzić lokalnie pełny zestaw: 1 367 passed, 23 skipped; compileall/module catalog/JavaScript syntax PASS.
- [x] Audyt workflow i manualny gate publikacji release; tag push nie publikuje.
- [~] CI na kodowym SHA 608e2e02: Linux i Cloud/PostgreSQL PASS; Windows/macOS jeszcze pending w ostatnim odczycie.
- [~] Weryfikacja release workflow na nowym SHA i pełne finalne CI.
- [ ] Ręczny odbiór PC właściciela, pomiar RPO/RTO, OS sandbox i bezpieczna anulacja aktywnego inference/workera pozostają zewnętrznymi bramkami.



## Blok C — końcowa regresja 18 strumieni (2026-12-28)

- [x] PostgreSQL session expiry, token hash persistence and revocation regression.
- [x] PostgreSQL fixed-window rollover regression for shared Cloud rate limiting.
- [x] Parallel orchestrator failure/join/reuse regression.
- [x] Full local suite: 1,368 passed, 25 skipped, 0 failed.
- [~] Final cross-platform and PostgreSQL CI for SHA 5536a7a3; Windows installer in progress, Astra/macOS pending at last observation.
- [ ] Owner-PC acceptance, production-like RPO/RTO, OS sandbox, cooperative subprocess cancellation and legal/privacy owner inputs.


## PostgreSQL session regression follow-up — 2026-12-28

- [x] Diagnose CI failure as UUID object/string comparison mismatch in a test assertion.
- [x] Normalize the test comparison without changing production session behavior.
- [~] Verify the fix with Cloud/PostgreSQL and all platform workflows on one exact final SHA.
- [ ] Retain owner-PC, RPO/RTO, OS sandbox and legal/privacy gates as external requirements.


## Owner acceptance and recovery preparation — 2026-12-28

- [x] Publish a reproducible owner-PC acceptance checklist.
- [x] Document local SQLite backup/restore drill and PostgreSQL restore safety requirements.
- [x] Document sandbox platform restrictions and legal/privacy owner inputs.
- [~] Await owner execution and evidence for PC acceptance and measured RPO/RTO.
- [~] Await complete CI for exact documentation HEAD `64ac66c1`; Cloud/PostgreSQL and Ubuntu passed on parent code SHA `6c6b98fc`, Windows/macOS remained in progress/queued.
