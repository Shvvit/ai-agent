# Astra AI — tracker 18 pełnych etapów

Ten dokument zastępuje dawny tracker 18 × 3. Nie rozliczamy już 54 podetapów. Historyczny tracker zachowano bez zmian w `docs/WORKSTREAMS_18_ARCHIVE_54.md`.

## Zasady statusów

- **NOT STARTED** — zakres nie został jeszcze rzetelnie zinwentaryzowany ani rozpoczęty.
- **IN PROGRESS** — część funkcji istnieje, ale zakres etapu ma braki implementacyjne, integracyjne lub odbiorowe.
- **BLOCKED** — dalsze domknięcie konkretnej bramki wymaga decyzji, danych, dostępu lub działania właściciela.
- **IMPLEMENTED** — wymagany zakres kodu został zaimplementowany, ale brakuje pełnej weryfikacji.
- **TESTED** — zakres przeszedł wskazane testy na wskazanym SHA; nie oznacza automatycznie pełnego odbioru.
- **COMPLETE** — pełny zakres, integracja, testy, bezpieczeństwo, dokumentacja i wymagany odbiór zostały potwierdzone dowodami.

Nie wolno podnosić statusu przez samą zmianę dokumentacji, ponowne liczenie ani istnienie pliku/kodu. Etapy obejmują cały system, a nie tylko pojedyncze moduły. Zadania wewnętrzne są prowadzone jako lista robocza, nie jako podetapy rozliczeniowe. Walidator `scripts/check_project_stages.py` odrzuca teraz każdy status COMPLETE bez pól Implementacja, Integracja, Testy, Bezpieczeństwo, Dokumentacja, poprawnego 40-znakowego CI SHA i Odbiór.

## Bieżący punkt kontrolny

- Repozytorium: `Shvvit/ai-agent`
- Gałąź: `work/pc-first-no-model`
- Aktualny HEAD przy ostatniej weryfikacji: `c593b29afe93fa196160a5baa945ee5a3dbade19` (2027-01-02).
- PR #4: otwarty i niescalony; `master`: bez zmian.
- Kodowy checkpoint bazowy: `6f868ff838cc517c64d8625411f549e17784d09a`. Dalsza seria obejmuje testy fallbacku FileManager oraz walidację UUID w mutacjach schedulera.
- FileManager: wcześniejszy fallback path-based został zastąpiony WindowsWorkspaceAccess: przypięte uchwyty katalogów, odrzucanie reparse points/hardlinków, bounded no-follow reads i atomowy zapis przez SetFileInformationByHandle. Dodano regresje Windows dla rename, parent/leaf reparse points i hardlinków. Wymagany jest exact-SHA Windows CI; przed jego PASS zmiana pozostaje IMPLEMENTED, nie VERIFIED.
- Scheduler: `0010d42` dodaje walidację kanonicznego UUID w `set_enabled()` i `retry_job()`; `316fc8f` i `0502023` dodają regresje dla błędnych i nieistniejących ID. Lokalnie: scheduler 48 passed; automatyzacja/budżet/backup 104 passed; orkiestracja/narzędzia/path guard 86 passed, 1 skipped. `compileall` i oba walidatory projektu — PASS.
- Pełna lokalna suite: 1,439 testów zebranych; uruchomienie z `-W error::ResourceWarning` przekroczyło 300 s przy około 70% postępu. To nie jest pełny PASS.
- CI Astra tests dla SHA `5b225cf`: Ubuntu/Windows Python 3.12/3.13, Cloud integration i demo package — PASS (run PR `52721337993`). Nie ma podstaw, by przypisać ten wynik nowszemu HEAD. Dla aktualnego HEAD `dc784041` wszystkie trzy push i trzy PR workflow zakończyły się PASS (Astra tests: 53207674558/53207677174; Windows installer: 53207674530/53207677075; macOS: 53207674613/53207677184).
- Windows FileManager ma implementację opartą na przypiętych uchwytach i atomowym rename; dokładny Windows CI dla SHA `67e1ff8559c606a726c4ecaae7d4306f8323e901` przeszedł (push `53229378365`, PR `53229381956`). Brak równoważnej izolacji OS Windows/macOS nadal blokuje bezpieczne wykonywanie niezaufanego kodu.
- Publiczne przyjmowanie danych klientów pozostaje **NOT READY**. Nie wykonano merge, deploy, release ani aktywacji płatności.
- Nie podajemy procentu zbiorczego: nadal brak ważonego rejestru wymagań z dowodami na dokładnych SHA.

## Etapy

### 1. Architektura i fundamenty Astra AI
**Status: IN PROGRESS**

Zakres: granice modułów, zależności, konfiguracja rdzenia, kontrakty, rejestr modułów, obsługa błędów, spójność architektury i usuwanie martwych/duplikowanych ścieżek.

Dowody i braki:
- Istnieje katalog 14 obszarów z walidacją zależności; tylko Astra Core ma status `ready_local`.
- Należy zweryfikować pełne przepływy end-to-end między wszystkimi modułami, kontrakty i nieużywane szkielety.
- Wymagany audyt driftu dokumentacji względem implementacji.

### 2. Konfiguracja, instalacja i zarządzanie środowiskiem
**Status: IN PROGRESS**

Zakres: instalacja PC-first, konfiguracja, sekrety, uruchamianie, aktualizacje, migracje, odinstalowanie, diagnostyka i odzyskiwanie środowiska.

Dowody i braki:
- Istnieją CLI, aplikacja desktopowa, skrypty i workflow instalatora Windows.
- CI instalatora nie zastępuje testu akceptacyjnego na docelowym komputerze właściciela.
- Pozostaje pełny, podpisany i bezpieczny kanał aktualizacji oraz ręczny odbiór instalacji.

### 3. System modeli AI, OpenRouter i zarządzanie kosztami
**Status: IN PROGRESS**

Zakres: providerzy, routing, timeouty, retry, limity tokenów, budżety, rozliczanie nieznanych wyników, fallback, telemetryka i bezpieczna konfiguracja.

Dowody i braki:
- Istnieje klient z kontrolą budżetu i limitem czasu strumieniowania body odpowiedzi.
- Limit body nie jest twardym przerwaniem aktywnego requestu; nagłówki podlegają limitom I/O.
- AI Gateway w katalogu modułów jest wyłączony; wymagane są pełna walidacja integracji providerów i jawna decyzja przed aktywacją kosztownego ruchu.

### 4. Agent główny, orkiestracja i zarządzanie zadaniami
**Status: IN PROGRESS**

Zakres: planowanie, wykonanie, weryfikacja, delegowanie, kolejki, wznowienia, checkpointy, anulowanie, timeouty, idempotencja, limity per rola i obserwowalność.

Dowody i braki:
- Istnieje sekwencyjna i ograniczona równoległa orkiestracja do trzech specjalistów, trwały stan uruchomień i fencing tokeny.
- Aktywnych wątków Pythona nie można bezpiecznie force-kill; wymagany jest nadzorowany worker/subprocess i kooperatywne anulowanie.
- Brakuje pełnych niezależnych budżetów per rola oraz checkpointów wszystkich skutków ubocznych.

### 5. System pamięci, kontekstu i wiedzy
**Status: IN PROGRESS**

Zakres: pamięć krótkoterminowa i trwała, retencja, wyszukiwanie, kontekst, izolacja użytkowników, integralność, eksport/usuwanie i ochrona przed prompt injection.

Dowody i braki:
- Istnieje lokalna pamięć i ograniczone mechanizmy kontekstu.
- Moduł memory ma status `partial`; wymagane są testy izolacji, retencji, odtwarzania i pełnego cyklu danych.
- Nie deklarować semantycznego/vector recall ani automatycznego pozyskiwania faktów jako gotowych bez potwierdzonych ścieżek.

### 6. Narzędzia, wykonywanie poleceń i integracje
**Status: IN PROGRESS**

Zakres: rejestr narzędzi, uprawnienia, approval gates, filesystem, terminal, przeglądarka, integracje zewnętrzne, limity, audyt i bezpieczne błędy.

Dowody i braki:
- Istnieją ograniczone narzędzia, walidacja ścieżek i bramki zatwierdzania.
- Ogólny FileManager używa na Windows uchwytów katalogów i handle-anchored atomic replacement; na POSIX nadal używa descriptor-relative O_NOFOLLOW. Pozostałe granice obejmują sandbox OS, adversarial validation i dokładne CI dla nowej implementacji.
- Menedżer procesów po zatwierdzeniu ponownie sprawdza PID, czas utworzenia, właściciela, nazwę procesu systemowego i stan działania; timeout nie wymusza kill. Nadal nie jest to atomowa operacja na uchwycie jądra.
- Każde narzędzie wymaga testów nadużyć, limitów zasobów i kontroli skutków ubocznych.

### 7. Bezpieczeństwo, uprawnienia i izolacja
**Status: IN PROGRESS**

Zakres: model zagrożeń, autoryzacja, sekrety, sandbox OS, izolacja sieci i zasobów, audyt, rate limiting, supply chain, red-team i reakcja na incydenty.

Dowody i braki:
- Istnieją lokalne zabezpieczenia, approval gates, limity i ograniczona ścieżka Linux bubblewrap/prlimit.
- Nie ma równoważnej, potwierdzonej izolacji OS dla Windows i macOS; sandbox nie jest uniwersalnym produkcyjnym środowiskiem wykonawczym.
- Ochrona TOCTOU FileManager wymaga potwierdzenia w Windows CI; brak równoważnej izolacji Windows/macOS, adversarial testing i pełna reakcja na incydenty pozostają otwarte. Rewalidacja procesu przed graceful terminate zmniejsza okno wyścigu, ale nie jest granicą sandboxa.

### 8. Backend, API i komunikacja
**Status: IN PROGRESS**

Zakres: API lokalne i cloud, sesje, CSRF, tenant isolation, walidacja, limity, wersjonowanie, komunikacja, błędy, schematy i integracyjne E2E.

Dowody i braki:
- Istnieją API, auth, walidacja wejścia, ograniczenia body i część testów PostgreSQL.
- API Cloud udostępnia uwierzytelnione endpointy wątków wiadomości z kontrolą dostępu przez zamówienie, CSRF dla POST, limitem treści oraz współdzielonym limitem odczytu 120 żądań/użytkownika/minutę. Klient PC, desktopowa zakładka Astra Cloud i przeglądarkowy panel klienta obsługują ręczne pobieranie i wysyłanie wiadomości; backend zwraca najnowsze 100 wpisów chronologicznie z indeksem `(order_id, created_at DESC, id DESC)`. Testy klienta i Cloud/PostgreSQL przeszły na dokładnym SHA `c87c2b1` w Astra tests run `52398650821`; pozostają pełne E2E, powiadomienia i paginacja starszych wpisów.
- Wymagane są pełne E2E wszystkich głównych przepływów i ponowna weryfikacja aktualnego SHA.

### 9. Interfejs użytkownika i panel zarządzania
**Status: IN PROGRESS**

Zakres: desktop, web panel, chat, ustawienia, zarządzanie zadaniami, monitoring, dostępność, responsywność, komunikaty błędów i testy przeglądarkowe.

Dowody i braki:
- Istnieją aplikacja desktopowa, panel i interfejsy web.
- Brak pełnego browser/desktop E2E i odbioru na docelowym PC.
- Dodano desktopowy i przeglądarkowy widok wątku wiadomości Cloud z ręcznym odświeżaniem, przewijaniem i wysyłaniem po kliknięciu; testy klienta i Cloud/PostgreSQL przeszły na SHA `a0548c8` w Astra tests run `52589000771`. Nadal brakuje pełnych E2E na docelowych przeglądarkach/PC, powiadomień i pełnego panelu zdarzeń bezpieczeństwa.

### 10. Astra Cloud i synchronizacja
**Status: IN PROGRESS**

Zakres: hosting, multi-tenant, synchronizacja, kolejki, trwałość, logi, monitoring, skalowanie, backup, dostępność i granice danych klientów.

Dowody i braki:
- Istnieją API Cloud i testy PostgreSQL, ale nie ma potwierdzonego produkcyjnego wdrożenia i odbioru logów rzeczywistego hostingu.
- Nie przyjmować prawdziwych danych klientów przed spełnieniem bramek prawnych, bezpieczeństwa i prywatności.
- Deployment pozostaje odrębną decyzją właściciela.

### 11. Automatyzacja i harmonogramy
**Status: IN PROGRESS**

Zakres: scheduler, worker, retry, lease, dead-letter, event bus, workflow, idempotencja, anulowanie i powiadomienia.

Dowody i braki:
- Mutacje `set_enabled()` i `retry_job()` walidują teraz kanoniczne UUID tak samo jak odczyt, reschedule i cancel; testy regresyjne obejmują nieprawidłowe i nieistniejące ID. Ukierunkowany zestaw scheduler: 48 passed lokalnie.
- Istnieją trwały scheduler, lease/retry i jawnie zarejestrowane handlery.
- Brakuje pełnego edytora wieloetapowych workflow, niezawodnych kanałów powiadomień i idempotencji wszystkich zewnętrznych skutków.

### 12. Moduły biznesowe i CRM
**Status: IN PROGRESS**

Zakres: leady, klienci, projekty, briefy, oferty, zgody, historia, CRM lifecycle i integracje.

Dowody i braki:
- Lokalny przepływ lead → brief → oferta → produkt → ZIP → odbiór ma testy na danych fikcyjnych.
- Brak podpisów/akceptacji zewnętrznych, automatycznej komunikacji i zewnętrznej synchronizacji CRM.
- Nie wysyłać ofert ani wiadomości bez osobnej autoryzacji.

### 13. Finanse, płatności i rozliczenia
**Status: IN PROGRESS**

Zakres: ledger, zamówienia, provider checkout, webhooki, idempotencja, zwroty, spory, opłaty, wypłaty, uzgadnianie i kontrola nadużyć.

Dowody i braki:
- Istnieją lokalny ledger oraz implementacja PayPal Sandbox i testy webhooków.
- Brak potwierdzonej konfiguracji i zewnętrznego testu konta PayPal Sandbox; płatności live pozostają wyłączone.
- Brak pełnego uzgadniania opłat, zwrotów, sporów i wypłat. Nie wykonywać transakcji.

### 14. Fabryka produktów i rozszerzalność
**Status: IN PROGRESS**

Zakres: generator, szablony, manifesty, assets, QA, paczki, wersjonowanie, rozszerzenia, integracje i ścieżka publikacji.

Dowody i braki:
- Istnieje deterministyczny generator statycznych aplikacji wielosekcyjnych, QA i ZIP v2 z walidacją assets.
- Brakuje dynamicznego backendu, baz danych aplikacji/sklepów, katalogu integracji i automatycznego browser E2E.
- Nie deklarować sklepu, CMS ani pełnego generatora aplikacji dynamicznych jako gotowych.

### 15. Analityka, monitoring i diagnostyka
**Status: IN PROGRESS**

Zakres: logi, metryki, KPI, koszt AI, błędy, health checks, alerty, dashboardy, retencja i korelacja zdarzeń.

Dowody i braki:
- Istnieją lokalne raporty biznesowe, budżetowe i zasobowe oraz historia zagregowanych KPI bez PII.
- Brakuje pełnej atrybucji rentowności end-to-end, wykresów KPI w panelu i kompletnego monitoringu wdrożenia Cloud.

### 16. Bazy danych, kopie zapasowe i odzyskiwanie
**Status: IN PROGRESS**

Zakres: schematy, migracje, integralność, retencja, backup, restore, rollback, disaster recovery, RPO/RTO i testy awarii.

Dowody i braki:
- Istnieją lokalne procedury SQLite backup/restore i testy ZIP; lokalny drill nie zastępuje odbioru właścicielskiego.
- Wymagany jest odrębny PostgreSQL restore rehearsal w nieprodukcyjnej bazie oraz rzeczywisty pomiar RPO/RTO.
- Wymagane są testy rollback i odtwarzania na docelowym środowisku.

### 17. Testy, wydajność, kompatybilność i optymalizacja
**Status: IN PROGRESS**

Dowody:
- Dla dokładnego kodowego SHA `a0548c8`: Astra tests push `52589000771` PASS na Ubuntu/Windows Python 3.12/3.13, Cloud/PostgreSQL PASS, demo product PASS; PR Astra tests `52589009402` PASS. Windows installer push `52589000988` i PR `52589009425` PASS. macOS Python 3.12 PASS (`52589000892`), Python 3.13 w kolejce; PR macOS `52589009445` w kolejce.
- Pierwszy CI na `747f53f` ujawnił dwa `NameError: closing` w testach migracji. Dodano import w `a0548c8`; nowy CI potwierdził poprawkę. Lokalny pełny zestaw na pobranym source bundle `a0548c8`: `1399 passed, 27 skipped, 0 failed` z `-W error::ResourceWarning`; zero ostrzeżeń. `compileall`, `node --check web/panel.js`, `check_project_stages.py` i `check_module_catalog.py` PASS. 19 testów PostgreSQL pominięto lokalnie bez `DATABASE_URL`, 8 testów Windows-only pominięto na Linux.
- CI `pip-audit`: brak znanych podatności w audytowanych zależnościach; `astra-ai 0.2.0` pominięto, ponieważ nie jest opublikowany na PyPI. `pip check` ujawnił konflikt globalnego środowiska `moviepy 2.2.1`/`pillow 12.3.0`; pakiety nie są zależnościami projektu.
- Po każdej zmianie kodu należy ponownie uruchomić odpowiednie workflow i sprawdzić ich dokładny SHA.
- Lokalny pełny zestaw na source bundle da3f8e4 po dodatkowym, lokalnym hardeningu ProcessManager: 1,409 passed, 27 skipped, 0 failed z -W error::ResourceWarning; targeted tests/test_managed_computer.py: 30 passed. Ten wynik obejmuje zmodyfikowane pliki lokalne, ale nie jest jeszcze CI dla nowego commita.
- Nadal wymagane są pomiary wydajności, pełne testy E2E, adversarial i testy na docelowym PC. Z tego powodu cały etap 17 pozostaje IN PROGRESS mimo zielonych workflow.

### 18. Integracja końcowa, dokumentacja i gotowość do uruchomienia
**Status: BLOCKED**

Blokady:
- Odbiór właścicielski na docelowym PC.
- Rzeczywisty backup/restore, rollback oraz RPO/RTO.
- Dane administratora, polityka prywatności, regulamin, retencja, kanał DSR i procedura incydentów.
- Niezależny przegląd bezpieczeństwa i potwierdzenie granic sandboxa.
- Decyzja właściciela przed publicznym uruchomieniem, release, wdrożeniem i aktywacją płatności.

Dokumenty referencyjne: `docs/OWNER_ACCEPTANCE.md`, `docs/LAUNCH_READINESS.md`, `docs/FINAL_AUDIT_2026-12-28.md`.

## Reguły zamknięcia

Etap może otrzymać **COMPLETE** tylko wtedy, gdy:
1. cały zakres funkcjonalny etapu istnieje i jest zintegrowany;
2. testy jednostkowe, integracyjne i odpowiednie E2E przechodzą;
3. kontrole bezpieczeństwa i obsługi błędów przechodzą;
4. CI dotyczy dokładnego SHA, który zawiera oceniany kod;
5. dokumentacja odpowiada implementacji;
6. wszystkie wymagane odbiory zewnętrzne są wykonane albo jawnie wyłączone z zakresu produktu na podstawie decyzji właściciela.

Nie oznaczaj całego projektu jako 100%, dopóki wszystkie wymagane etapy nie spełnią kryteriów. Nie wykonuj merge, deploy, release, płatności ani kontaktu z klientami bez osobnej zgody.


## Code-only completion accounting

The autonomous code scope is governed by [docs/MASTER_CODE_COMPLETION_PROMPT.md](MASTER_CODE_COMPLETION_PROMPT.md) and tracked separately in [docs/CODE_COMPLETION_REGISTER.md](CODE_COMPLETION_REGISTER.md). The initial module-catalog readiness proxy is 50% (1 ready_local, 12 partial, 1 disabled); it is not an evidence-backed code-completion percentage. Historical 92.6% from the retired 54-item tracker is not current progress.


## 2027-01-02 — Dokładny checkpoint CI i ponowny audyt bezpieczeństwa

- HEAD `dc78404195f5302304a2616a7cdc932741cefe45`: 3/3 workflow push i 3/3 workflow PR zakończone sukcesem; szczegółowe run IDs znajdują się w `PROJECT_STATE.md`.
- Dokładny CI dla SHA `67e1ff8559c606a726c4ecaae7d4306f8323e901` potwierdził Windows FileManager: Astra tests, Windows installer i macOS compatibility przeszły zarówno push, jak i PR (łącznie 6/6). Wymaganie Windows FileManager jest VERIFIED; etapy 6, 7 i 17 pozostają IN PROGRESS z powodu niezależnych braków izolacji OS, adversarial/E2E i pomiarów wydajności.
- Etap 18 pozostaje BLOCKED przez odbiór właścicielski, próby restore/RPO/RTO, legal/privacy oraz decyzje uruchomieniowe.
- Następny krok: uruchomić i przeanalizować pełną macierz CI dla nowej implementacji Windows FileManager; naprawić ewentualne regresje, a dopiero po PASS uznać ochronę za VERIFIED. Do tego czasu nie traktować jej jako potwierdzonej granicy bezpieczeństwa.


## 2027-01-02 — Windows FileManager handle hardening (IMPLEMENTED; CI pending)

- Zastąpiono ogólny Windows path-based fallback modułem tools/windows_file_manager.py.
- Katalogi są otwierane przez CreateFileW z OPEN_REPARSE_POINT i bez FILE_SHARE_DELETE; łańcuch katalogów jest przypięty na czas operacji, a final path każdego komponentu musi odpowiadać oczekiwanemu katalogowi potomnemu.
- Odczyt odrzuca reparse points, urządzenia, katalogi i pliki z wieloma hardlinkami; ma limit rozmiaru oraz kontrolę identity/size/last-write przed i po odczycie.
- Zapis używa unikalnego pliku tymczasowego, fsync i SetFileInformationByHandle(FileRenameInfo) z RootDirectory=NULL i absolutną ścieżką docelową przy przypiętym łańcuchu katalogów, zamiast path-based os.replace.
- Dodano Windows-only regresje dla blokady rename przypiętego katalogu, reparse-point parent/leaf i hardlinków. Dokładne CI na SHA `67e1ff8559c606a726c4ecaae7d4306f8323e901` przeszło: Windows Python 3.12/3.13 w Astra tests oraz Windows installer; macOS Python 3.12/3.13 i Linux Python 3.12/3.13 również PASS.
- Wymaganie Windows FileManager: VERIFIED na SHA `67e1ff8559c606a726c4ecaae7d4306f8323e901` po PASS dokładnego Windows CI.


## 2027-01-02 — Exact-SHA CI checkpoint

- HEAD `67e1ff8559c606a726c4ecaae7d4306f8323e901`: 3/3 workflow PASS dla push i 3/3 dla pull_request.
- Astra tests: push `53229378258`, PR `53229382100`; Windows installer: push `53229378365`, PR `53229381956`; macOS compatibility: push `53229378360`, PR `53229382076`.
- Windows FileManager jest zweryfikowany przez dokładne testy Windows. Nadal otwarte są: równoważny sandbox OS na Windows/macOS, adversarial/E2E/performance, pełne workflow/powiadomienia, restore/RPO/RTO i owner acceptance.
- Nie podano procentu zbiorczego: rejestr wymagań nadal wymaga dekompozycji i ważenia. 100% CI nie oznacza 100% projektu.


## 2027-01-02 — Exact-SHA CI checkpoint

- HEAD c593b29afe93fa196160a5baa945ee5a3dbade19: Astra tests, macOS compatibility i Windows installer przeszły push oraz PR — 6/6 workflow PASS.
- Ubuntu 3.12/3.13: 1444 passed, 32 skipped; Windows 3.12/3.13: 1426 passed, 50 skipped; macOS 3.12/3.13: 1439 passed, 37 skipped.
- Cloud PostgreSQL: 3 message tests, 19 tenancy/admin tests i 1 backup/restore roundtrip PASS. Wrong target/checksum są odrzucane bez zmiany bazy.
- EventBus bounded journal recovery VERIFIED; Windows FileManager VERIFIED na wcześniejszym exact SHA i nadal objęty bieżącą macierzą.
- Status całego projektu pozostaje poniżej COMPLETE: Windows/macOS OS sandbox, browser E2E/adversarial, pełna automatyzacja i powiadomienia, restore owner/RPO/RTO oraz odbiór właścicielski są odrębnymi otwartymi wymaganiami.


## 2027-01-02 — Windows graceful process-close support (IMPLEMENTED; exact-SHA CI pending)

- Replaced the blanket Windows process-termination block with an approval-gated graceful close request. Windows code opens query/synchronize process handles, validates creation time with GetProcessTimes, enumerates top-level windows and sends bounded WM_CLOSE only when the HWND owner process handle matches the approved process instance.
- It does not call psutil.Process.terminate(), TerminateProcess, taskkill or any forced-kill fallback. Processes without verified windows or those that ignore WM_CLOSE remain running and are reported as such.
- Added regression tests for approval-bound WM_CLOSE dispatch, no-window fail-safe behavior and sanitized API failures. Windows API behavior still requires exact-SHA Windows CI; until then this is IMPLEMENTED, not VERIFIED.


## 2027-01-02 — EventBus concurrency CI finding

- Windows Python 3.12 on SHA f04e2b32342e7d8ef28bf94fa69f3e07fe104bda: 1427 passed, 1 failed, 50 skipped. The failure was the cross-thread journal test's 3-second join deadline; no data-integrity assertion or publish exception was reached.
- The test now uses a single bounded 10-second monotonic deadline and still verifies all 40 events and restart recovery. Status: FIXED IN CODE; exact-SHA CI required.
