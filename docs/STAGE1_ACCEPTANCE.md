# Astra City — kryteria odbioru Etapu 1

**Status: NIEUKOŃCZONY — fundament jest szeroki, ale 14 obszarów nie osiągnęło jeszcze pełnej gotowości.**

Ten dokument oddziela potwierdzone wyniki od brakujących elementów. Status `ready_local` oznacza wyłącznie lokalny, przetestowany fundament, a nie gotowość komercyjną lub produkcyjną.

## Potwierdzona baza

- Repozytorium: `Shvvit/ai-agent`.
- Wspólna gałąź: `work/pc-first-no-model`.
- Zweryfikowany kodowy HEAD: `1db3bff0bcd3422dd0960a08a69247ece20985e4`.
- GitHub Actions push i PR: Astra tests `52021444534` / `52021448715`, macOS compatibility `52021444522` / `52021448692`, Windows installer `52021444511` / `52021448703` — wszystkie success.
- CI: Ubuntu i Windows, Python 3.12/3.13; macOS, Python 3.12/3.13; PostgreSQL integration; compile; test suite; package build/smoke; dependency audit; skrypty instalacyjne.
- Test matrix: Linux Python 3.12/3.13 — 1124 passed, 19 skipped; Windows Python 3.12/3.13 — 1102 passed, 41 skipped; macOS Python 3.12/3.13 — 1119 passed, 24 skipped.
- Compile, package smoke (wheel, CLI startup, worker, uninstall), PostgreSQL/cloud integration, dependency audit i Windows installer smoke — PASS.
- Demo Northline Home: ZIP 2331 B, SHA-256 `ff1f73d90387241125a9af7bd2b55f312203f34c31cf1ef4883b3ffd6ea7f52f`, `verified: true`.
- `master` pozostaje nietknięty.

## Status 14 obszarów

Źródłem prawdy o funkcjach i statusach pozostaje `docs/MODULE_CATALOG.md`.

| Obszar | Status katalogu | Warunek dalszego odbioru |
|---|---|---|
| Astra Core | ready_local | wspólny, trwały rejestr modułów i lifecycle obejmujący wszystkie entrypointy |
| AI Gateway | disabled | pozostaje wyłączony do osobnej decyzji; bez testu z prawdziwym API nie wolno oznaczać jako gotowy |
| Pamięć i wiedza | partial | dalsze kontrakty wiedzy/retrieval; brak automatycznego zapisu rozmów jest świadomy |
| Agenci i narzędzia | partial | bezpieczna orkiestracja i role specjalistyczne; bez aktywacji modeli pozostają ograniczone |
| Fabryka produktów | partial | dynamiczny backend/sklep, browser E2E i ręczny odbiór; obecny generator tworzy statyczne aplikacje wielowidokowe |
| CRM | partial | umowy/podpis klienta, zewnętrzna akceptacja i pełny obieg dostawy; lokalny append-only rejestr decyzji i rewizji zakresu jest zaimplementowany |
| Centrum finansowe | partial | rozliczenia i raportowanie; transfery i płatności pozostają wyłączone |
| Infrastruktura | partial | pełny restore rehearsal i aktualizacje z rollbackiem |
| Security Center | partial | adversarial testy i równoważne granice sandbox na wspieranych OS |
| Automation Center | partial | pełniejszy edytor workflow i kontrolowane integracje |
| Analytics | partial | trwała historia KPI i rentowności end-to-end |
| Astra Cloud i panel | partial | browser E2E, kontrola izolacji i potwierdzony deployment nieprodukcyjny/produkcyjny dopiero po autoryzacji |
| Instalacja PC-first | partial | ręczna instalacja i odbiór na docelowym komputerze oraz aktualizacja/rollback |
| Knowledge & Developer Experience | partial | macierz gotowości, pokrycie i spójna dokumentacja całego katalogu |

## Otwarte bramki wymagane przed deklaracją ukończenia

- [ ] Ręczna instalacja na docelowym komputerze i test uruchomienia desktopu.
- [ ] Test podstawowych przepływów UI na docelowym PC: diagnostyka, CRM, projekty, skarbonka i scheduler.
- [ ] Pełne browser/GUI E2E dla panelu i lokalnego storefrontu.
- [ ] Udokumentowany globalny lifecycle/wyłącznik obejmujący legacy entrypoints albo jawnie udokumentowana granica każdego procesu.
- [ ] Adversarial testy bezpieczeństwa dla granic narzędzi, sandboxa, plików, sesji i API.
- [ ] Próba odtworzenia kopii na odizolowanym, testowym środowisku; nie na danych produkcyjnych.
- [ ] Weryfikacja aktualizacji i rollbacku na PC.
- [ ] Końcowy pełny CI na ostatnim commicie po wszystkich poprawkach.
- [ ] Przegląd prawny/prywatności przed przyjmowaniem prawdziwych danych klientów.

## Granice, których nie wolno obchodzić

- AI API pozostaje wyłączone domyślnie; zero lokalnego inference i zero Ollama.
- Brak dodatkowych modeli i płatnych usług.
- Brak Stripe Live, transferów, zakupów, doładowań API, wysyłki ofert i automatycznego kontaktu.
- Brak produkcyjnego wdrożenia i przesyłania prywatnych danych poza uzgodnioną infrastrukturę.
- Ze względu na wiek właściciela kwestie działalności, danych klientów, płatności i zobowiązań prawnych wymagają udziału rodzica/opiekuna.
- BOS jest osobnym etapem i nie wchodzi do tego odbioru.

## Reguła końcowa

Nie oznaczać Etapu 1 jako ukończonego, dopóki wszystkie wymagane pozycje nie mają dowodów. Przejście CI nie zastępuje testu na fizycznym PC, browser E2E, próby restore ani weryfikacji prawnej.


## Aktualizacja odbioru — 2026-12-26

Aktualny punkt odniesienia: branch `work/pc-first-no-model`, HEAD `0dc6a0f7f82de9305fa5783efa41c9c08081bf37`, PR #4 OPEN, base `master`, bez merge.

### Potwierdzone dla dokładnego HEAD
- Astra tests PR run `52018851767`: PASS (Linux/Windows Python 3.12/3.13, PostgreSQL/cloud integration, demo package).
- macOS compatibility PR run `52018851751`: PASS (Python 3.12/3.13).
- Windows installer PR run `52018851763`: PASS (verify, build, install/start smoke, uninstall data-safety).
- Push Astra tests `52018847799`, macOS compatibility `52018847826` i Windows installer `52018847820`: PASS.
- Testy na dokładnym kodowym SHA: Linux Python 3.12/3.13 — 1117 passed, 18 skipped; Windows Python 3.12/3.13 — 1094 passed, 41 skipped; macOS Python 3.12/3.13 — 1112 passed, 23 skipped.
- PostgreSQL/cloud integration, wheel/package smoke, CLI startup/worker/uninstall, Windows installer build i smoke-test — PASS.
- Demo Northline Home: ZIP 2331 B, SHA-256 `ff1f73d90387241125a9af7bd2b55f312203f34c31cf1ef4883b3ffd6ea7f52f`, `verified: true`; paczka zawiera manifest aplikacji SHA-256.
- Generator statycznej aplikacji i CLI manifestu przeszły testy w pełnym CI push/PR; generator nie jest pełnym sklepem ani aplikacją backendową.

### Nadal otwarte bramki
- [ ] Instalacja, uruchomienie, restart, backup/restore, aktualizacja/rollback i deinstalacja na docelowym komputerze użytkownika.
- [ ] Browser/GUI E2E panelu, storefrontu i desktopu.
- [ ] Niezależny adversarial security review, w tym granice sandboxa i testy sesji/API.
- [ ] Odtworzenie backupu na odizolowanym środowisku i potwierdzone RPO/RTO.
- [ ] Uzupełnienie prawdziwych danych administratora, polityk, regulaminu, retencji i procedur przed prawdziwymi danymi klientów.
- [ ] PayPal Sandbox E2E po konfiguracji przez właściciela i osobnej zgodzie; Live payments pozostają wyłączone.

Status Etapu 1 pozostaje NIEUKOŃCZONY. Zielone CI nie zastępuje testów na docelowym PC, E2E, restore ani prawnej gotowości. AI Gateway, public registration i Live payments pozostają wyłączone. Brak merge, produkcyjnego wdrożenia i operacji finansowych.


### CRM — lokalny rejestr decyzji i rewizji zakresu
- Dodano wymagane potwierdzenie `APPROVE`/`REJECT`, migawki SHA-256 oferty/zakresu, weryfikację zmian po decyzji oraz append-only relacje rewizji.
- Rewizja tworzy nowy szkic powiązany z poprzednią zatwierdzoną ofertą; stary zakres nie jest nadpisywany.
- Testy concurrency, append-only, tamper detection, Unicode i pełne CI push/PR dla SHA `c521c5ad25db2a0fa6bf0f3cc76b18631c56c5bd` — PASS.
- Rejestr opisuje lokalną decyzję właściciela, nie podpis klienta ani dowód zewnętrznej akceptacji.


### Windows asset traversal — deterministic rename race test
- Test Windows otwiera uchwyt zablokowany przed FILE_SHARE_DELETE, próbuje zmienić nazwę katalogu podczas enumeracji i potwierdza, że podmiana jest blokowana, a odczyt pozostaje poprawny.
- Windows Python 3.12/3.13 i pełne CI push/PR dla SHA `1db3bff0bcd3422dd0960a08a69247ece20985e4` — PASS.
- Szerszy adversarial audit ZIP/auth oraz ręczny odbiór fizycznego PC pozostają otwarte.


## Aktualizacja audytu — 2026-12-27

- Aktualny branch HEAD: `76fa78763d916e875de7b48e80a8034200b10a92` na `work/pc-first-no-model`; PR #4 OPEN, niescalony.
- Dla tego SHA wymagane workflow push/PR Astra tests, macOS compatibility i Windows installer były w toku w chwili audytu; brak końcowego wyniku CI dla tego checkpointu.
- Dodane testy backup/restore rozszerzają pokrycie ścieżek Windows, kolizji nazw, uprawnień i plików specjalnych. Nie zastępują rzeczywistego restore drill na docelowym PC.
- Etap 1 pozostaje NIEUKOŃCZONY. Nadal wymagane są PC/browser E2E, dynamiczny backend/sklep, rollback, niezależny security review, PayPal Sandbox E2E po konfiguracji i zgodzie oraz legal/privacy readiness.
