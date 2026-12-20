## 2026-12-20 — Korekta regresji symlinków po pełnym CI
- Pierwsze uruchomienie macierzy wykazało trzy błędy wyłącznie w nowych testach: helper testowy traktował ścieżkę artefaktu (str) jak Path, a asercja nie odpowiadała komunikatowi resolvera workspace.
- Testy poprawiono, zachowując oczekiwane zachowanie resolvera: odrzucenie symlinków przez PermissionError. Sprawdzanie tworzenia i weryfikacji artefaktu używa teraz ścieżki workspace/relative_path.
- Ubuntu: 895 testów zaliczonych, 9 pominiętych, 3 błędy w regresjach dodanych w tej zmianie; Windows: 881 zaliczonych, 23 pominięte, te same 3 błędy. Cloud integration zakończona sukcesem.
- Po poprawce wymagane ponowne pełne CI dla nowego commita.

## 2026-12-20 — Bezpieczny odczyt artefaktów paczek i odporność audytu CI
- Product Factory: odczyt HTML i ZIP podczas tworzenia/weryfikacji paczki korzysta z deskryptorów plików, kontroli typu regular file, O_NOFOLLOW tam gdzie dostępne, zgodności inode/dev oraz kontroli rozmiaru i mtime po odczycie.
- Weryfikator ZIP pracuje na ograniczonym buforze bajtów, zamiast ponownie otwierać zmienną ścieżkę; dodano regresje symlinków artefaktu przy tworzeniu i weryfikacji.
- CI: pip-audit otrzymuje maksymalnie trzy próby z rosnącym opóźnieniem; błąd audytu nadal kończy job niepowodzeniem. Zmiana reaguje na wykryty timeout TLS do pypi.org w Ubuntu Python 3.12, nie wycisza podatności.
- Testy lokalne nie zostały uruchomione; wymagane pełne CI dla nowego HEAD.
- Ograniczenie: na platformach bez O_NOFOLLOW pozostaje ograniczone ryzyko wyścigu z uprzywilejowanym lokalnym procesem.

## 2026-12-20 — Zarządzanie cyklem życia automatyzacji
- Automation Center: dodano odczyt metadanych zadania po kanonicznym UUID, bez prezentowania payloadu w CLI.
- Dodano pauzę/wznowienie, zmianę interwału (60 s–1 rok) i anulowanie wyłącznie wstrzymanych zadań bez aktywnej dzierżawy.
- Operacje reschedule/cancel wykonują warunkowe zapisy SQLite; aktywny worker blokuje zmianę/usunięcie, a dead-letter wymaga jawnego retry.
- CLI: `/job-show <id>`, `/job-pause <id>`, `/job-resume <id>`, `/job-reschedule <id> <minuty>`, `/job-cancel <id>`.
- Testy dodane w `tests/test_scheduler_management.py`; testy lokalne nie zostały uruchomione, CI dla finalnego HEAD pozostaje wymagane.
- Ograniczenia: brak edytora wieloetapowych workflow i kanałów powiadomień zewnętrznych; handlerów z efektami ubocznymi nadal dotyczy semantyka at-least-once.

## 2026-12-20 — Weryfikacja integralności paczek Product Factory
- Dodano `BusinessPipeline.verify_delivery_package`: kontrola stanu QA, pliku artefaktu i ZIP bez rozpakowywania do workspace.
- Weryfikator wymaga dokładnie trzech wpisów (`index.html`, `HANDOVER.md`, `manifest.json`), odrzuca duplikaty, ścieżki dodatkowe, katalogi, szyfrowanie i nadmierne rozmiary.
- Porównuje HTML i manifest z zatwierdzonym artefaktem, ponownie uruchamia statyczne QA, sprawdza dokument przekazania i CRC ZIP.
- Dodano CLI `/product-package-verify <id>` z audytem wyniku; brak publikacji, wysyłki lub wdrożenia.
- Dodano testy poprawnej paczki, zmienionego manifestu, nieoczekiwanych wpisów, symlinka, brakującej paczki, identyfikatora i stanu QA.
- Testy dla bieżącego HEAD wymagają uruchomienia CI; nie wykonano lokalnego uruchomienia.

## 2026-12-20 — Trwała historia zagregowanych KPI Analytics
- Dodano AnalyticsHistoryStore zapisujący wyłącznie jawnie dozwolone agregaty CRM, projektów, produktów, księgi i podglądu skarbca; żadne opisy, nazwy firm ani kontakty nie są utrwalane.
- Zapis sprawdza typy, zakresy, zgodność sum statusów, salda księgi i waluty przed transakcją SQLite.
- Historia ma indeks miesiąc/waluta, stronicowany odczyt i konfigurowalną retencję (1–3650, domyślnie 365 rekordów); limit odczytu 100.
- CLI udostępnia `/analytics [YYYY-MM]` do jawnego zapisu snapshotu, `/analytics-history [limit]` do przeglądu oraz `/analytics-trend [limit]` do miesięcznych różnic KPI.
- Trend wybiera najnowszy snapshot dla każdego miesiąca i waluty, zwraca agregaty oraz różnice względem poprzedniego miesiąca z zarejestrowanym pomiarem.
- Dodano testy walidacji, prywatności, retencji, filtrów i integracji z rzeczywistymi magazynami.
- Testy i CI dla końcowego commita pozostają wymagane; nie wykonano lokalnego uruchomienia testów.

## 2026-12-20 — Kontrolowany obieg szkiców ofert CRM
- ProposalManager udostępnia odczyt oferty po kanonicznym UUID oraz listowanie newest-first z limitem 1–200 i offsetem do 1 000 000.
- Dodano warunkową decyzję draft → approved/rejected w transakcji SQLite; powtórne i nieaktualne decyzje są odrzucane.
- Dodano bezpieczny odczyt artefaktu przez deskryptor, O_NOFOLLOW, fstat i limit 128 KiB; dodano regresje symlinków, brakujących i nadmiernie dużych plików.
- Zaostrzono walidację tekstów, identyfikatora leada i waluty do kodu ASCII; odrzucono znaki sterujące, bez blokowania zwykłych nowych linii w zakresie oferty.
- Dodano testy ścieżek błędnych, brakujących rekordów, granic paginacji, stabilności stron i terminalności decyzji.
- CLI udostępnia stronicowaną listę, bezpieczny podgląd artefaktu oraz decyzję z osobnym potwierdzeniem APPROVE/REJECT.
- Decyzja i wpis historii CRM (`proposal.approved`/`proposal.rejected`) są zapisywane w tej samej transakcji SQLite.
- Decyzja jest wyłącznie lokalnym stanem przeglądu; nie wysyła oferty, nie podpisuje umowy, nie tworzy płatności i nie przesuwa środków.
- Pełne CI dla nowego HEAD pozostaje wymagane; testy lokalne nie zostały uruchomione w tej sesji.

## 2026-12-20 — Fail-closed rate limiting formularza zamówień
- OrderIntakeApp korzysta ze wspólnego SlidingWindowRateLimiter zamiast własnego słownika, który usuwał najstarsze aktywne limity przy churnie adresów.
- Twardy limit wynosi 4 096 kubełków klient/endpoint; po osiągnięciu limitu nowe klucze są odrzucane, a aktywne kubełki nie są wypierane.
- Wygasłe kubełki są odzyskiwane, limity zamówień i uploadów pozostają rozdzielone, a błędny zegar kończy się odmową.
- Dodano regresje przepełnienia pojemności, zachowania aktywnego limitu, odzyskiwania wygasłych kluczy i fail-closed.
- Ograniczenie: limiter pozostaje lokalny dla procesu i nie zapewnia ochrony rozproszonej; nie jest to gotowość do publicznego wdrożenia.
- Weryfikacja CI dla tego commita wymagana; nie deklarować ukończenia przed przejściem całej macierzy.

## 2026-12-20 — Pełna weryfikacja aktualnego fundamentu Astra City (HEAD aceea21)

- Potwierdzony HEAD wspólnej gałęzi: `aceea21cccbca3545837c6e89c063e115a238d73`; gałąź `work/pc-first-no-model`. `master` nie był zmieniany.
- GitHub Actions dla dokładnego HEAD zakończyły się sukcesem: Astra tests run `50642651444` oraz macOS compatibility run `50642651431`. Macierz obejmuje Ubuntu/Windows Python 3.12 i 3.13, macOS Python 3.12 i 3.13, integrację PostgreSQL, kompilację, składnię JS/PowerShell/Bash, testy pakietów oraz pip-audit.
- Pobrany z CI artefakt źródłowy odpowiadał dokładnie temu HEAD. Lokalnie: `python -m pytest -q` — **771 passed, 9 skipped**; `compileall`, `node --check` dla paneli i `bash -n` dla instalatorów/skryptów — sukces.
- Lokalny wheel `astra_ai-0.2.0-py3-none-any.whl` został zbudowany poprawnie (SHA-256: `7b5214a57a38b4f0b08f376b78879c2fee653b26c80cda5ef0823d07e935f897`). Dodatkowy import-smoke w odizolowanym środowisku bez zależności nie został zaliczony, ponieważ środowisko nie zawierało `psutil`; nie traktować go jako błędu pakietu ani jako udanego smoke testu. CI wykonało własny build i smoke test z zależnościami — sukces.
- **Etap Astra City nie jest ukończony.** Katalog 14 obszarów nadal klasyfikuje większość jako `partial`; AI Gateway pozostaje `disabled`. Dokładne luki i kryteria odbioru są opisane w `docs/MODULE_CATALOG.md`, `docs/ROADMAP.md` oraz nowym `docs/STAGE1_ACCEPTANCE.md`.
- Blokady odbioru: brak ręcznego odbioru instalacji na fizycznym PC; brak pełnego browser/GUI E2E; brak pełnego globalnego lifecycle/kill switch dla legacy entrypoints; brak potwierdzonego cloud production E2E i próby odtworzenia produkcyjnej kopii; brak gotowości prawnej do danych klientów. Nie aktywowano AI, płatności, wysyłki ofert ani produkcyjnego wdrożenia.
- To jest aktualizacja dowodów i kryteriów, nie deklaracja zakończenia całego miasta. Dalsza implementacja musi domknąć luki z katalogu, a końcowy CI musi dotyczyć finalnego commita.

## 2026-12-20 — Ścisłe decyzje uprawnień narzędzi
- Polityka uprawnień odrzuca błędne identyfikatory narzędzi, nieznane klasy ryzyka i niepoprawne metadane żądania.
- Dane przekazywane do callbacku zatwierdzającego są walidowane jako ograniczony obiekt JSON (maks. 8 KiB) i odłączane od danych wywołującego.
- Zgoda wymaga dokładnego bool `True`; wartości truthy i wyjątki nie mogą zatwierdzić operacji.
- Dodano testy regresji dla fałszywie truthy odpowiedzi, błędnych danych, limitów, izolacji mutacji i błędów callbacku. Weryfikacja CI wymagana.

- CI `3906104` wykryło wyłącznie wadliwy nowy test (NameError: używał niezaimportowanych symboli zamiast istniejącego wrappera WSGI); poprawiono test i dodano regresję dla pustego portu w Host. Kod produkcyjny dodatkowo odrzuca końcowy dwukropek. Pełne CI dla poprawki wymagane.

- CI dla `d9cbfff` ujawnił, że starszy test WSGI `tests/test_api.py` nie symulował nagłówka HTTP Host dostarczanego przez rzeczywisty serwer. Fixture poprawiono, dodając prawidłowy loopback Host, oraz osobny test braku nagłówka; kod ochronny pozostaje fail-closed. Pełny CI poprawki wymagany.

- Lokalny serwer: `wrap_local_app` odrzuca obce nagłówki Host dla wszystkich tras, w tym storefront, aby ograniczyć ryzyko DNS rebinding z przeglądarki; dodano testy loopback, obcych domen i błędnych authority. CI dla nowego commita wymagane.

- Pamięć projektu: wyszukiwanie SQLite traktuje znaki LIKE `%`, `_` i `\\` dosłownie, waliduje zakres projektu, długość zapytania i ścisły limit wyników także na poziomie magazynu; dodano regresje. CI dla nowego commita wymagane.

- FileManager: na POSIX odczyt, zapis atomowy i listowanie są zakotwiczone w deskryptorach katalogów; komponenty otwierane są z O_NOFOLLOW, pliki regularne są weryfikowane przez fstat, a staging ma uprawnienia 0600/0700. Dodano regresje symlinków rodzica/liścia oraz uprawnień. Windows używa jawnie oznaczonego fallbacku ścieżkowego; pełny CI wymagany.\n\n- CI dla `b784b1d` ujawnił dwa błędy asercji: `Path.resolve()` podążało za symlinkiem przed kontrolą komponentów. Kolejność walidacji poprawiono tak, aby sprawdzać leksykalne komponenty przed rozwiązywaniem ścieżki; pełny CI dla poprawki jest wymagany.\n\n## 2026-12-20 — Wspólny strażnik ścieżek workspace
- Przeniesiono walidację względnych ścieżek, składni Windows/POSIX, traversal i komponentów symlink do security.path_guard.resolve_confined_path.
- tools.path_security.resolve_workspace_path deleguje do wspólnej implementacji bez zmiany kontraktu wywołującego.
- Dodano testy ścieżek zagnieżdżonych, brakującego liścia, traversal, ścieżek absolutnych Windows/POSIX i dowiązań symbolicznych.
- Sama normalizacja ścieżki nie eliminuje TOCTOU; operacje na plikach wymagają bezpiecznego otwierania deskryptorów.

## 2026-12-20 — Ochrona kopii katalogu przed podmianą pliku
- Skan ZIP backupu zapisuje metadane zwykłych plików i otwiera je przez deskryptor zamiast ponownie otwierać ścieżkę w bibliotece ZIP.
- Weryfikowane są typ, rozmiar oraz identyfikatory urządzenia/inode; na POSIX używane jest O_NOFOLLOW. Zmiana pliku w trakcie odczytu przerywa kopię.
- Dodano regresję dla plików specjalnych (FIFO) na platformach, które je obsługują.
- CI i testy międzyplatformowe dla nowego commita wymagane.

## 2026-12-20 — Ograniczenie źródeł artefaktów instalatora
- Instalatory Linux/macOS i Windows sprawdzają, czy URL pobieranego wheel i SHA256SUMS wskazuje HTTPS oraz dokładną ścieżkę wydania repozytorium Shvvit/ai-agent; odrzucają obce hosty, dane logowania, query, fragmenty i nazwy ścieżkowe.
- curl wymusza HTTPS również dla przekierowań i ogranicza ich liczbę.
- Dodano regresje kontraktu skryptów instalacyjnych. CI dla nowego commita musi potwierdzić zgodność powłok i platform.
- Nie utworzono tagu, wydania ani wdrożenia.

## 2026-12-20 — Publikacja kopii z uprawnieniami przed atomową podmianą
- ZIP backup ustawia uprawnienia 0600 na pliku tymczasowym przed publikacją; błąd chmod nie pozostawia nowego archiwum opublikowanego mimo raportu niepowodzenia.
- Restore katalogu ustawia 0700 na staging przed zamianą celu; usuwa zmianę uprawnień już po opublikowaniu katalogu.
- Dodano testy uprawnień POSIX dla archiwum, katalogu i odtworzonych plików.
- Weryfikacja CI dla nowego commita jest wymagana.

## 2026-12-20 — Utwardzenie ścieżek kopii i odtwarzania
- SQLite backup/restore odrzuca jawne dowiązania symboliczne źródła i celu przed normalizacją ścieżki, zamiast po cichu operować na pliku docelowym dowiązania.
- ZIP backup prywatnych katalogów odrzuca dowiązanie symboliczne również po stronie celu; zachowuje istniejący cel bez zmian.
- Dodano regresje dla źródeł/celów SQLite oraz celu ZIP. Pełne CI dla nowego commita wymagane przed uznaniem etapu za ukończony.
- Zakres nie zmienia formatu kopii, nie usuwa automatycznie żadnych danych i nie wykonuje backupów poza lokalnym komputerem.

# Astra AI — Project State

## 2026-12-20 — Pięć bloków Astra City: Product Factory, CRM, Finance, Automation, Analytics
- Product Factory: odczyt pojedynczego projektu i aktualizacja wyłącznie nazwy/opisu; kanoniczne UUID; workspace_path pozostaje niezmienny. Dodano count_projects() używający SQL COUNT(*) bez ładowania opisów.
- CRM: update_lead odrzuca błędne typy statusów/ID, zbyt długie notatki i znaki sterujące; brak cichego obcinania danych.
- Finance: walidacja kwot/walut/kategorii/opisów; waluta jest normalizowana po walidacji; brak operacji transferowych.
- Automation: ścisłe parsowanie CSV; regresja sprawdza konkretnie csv.Error.
- Analytics: lokalny snapshot agregatów CRM/projektów/produktów/księgi/podglądu skarbca; bez PII, dokładny licznik projektów bez pobierania rekordów.
- CI: wcześniejszy run 50630178899 wykrył brak importu re (8 błędów na wszystkich platformach); poprawka jest na branchu. Run 50630439174 potwierdził sukces Ubuntu Python 3.12 i 3.13, Windows był jeszcze w toku. Kolejne zmiany wymagają nowego pełnego CI.
- Nie wykonano wdrożenia produkcyjnego, kontaktu z klientami, płatności, aktywacji modeli ani zmian w master.

# Astra AI — Project State

## 2026-12-20 — Pięć bloków Astra City: Product Factory, CRM, Finance, Automation, Analytics
- Product Factory: dodano odczyt pojedynczego projektu oraz aktualizację wyłącznie nazwy/opisu; identyfikatory są walidowane jako kanoniczne UUID, a ścieżka workspace pozostaje niezmienna.
- CRM: update_lead odrzuca nieprawidłowe typy statusów/ID, zbyt długie notatki i znaki sterujące; nie obcina po cichu danych.
- Finance: FinanceStore odrzuca float/bool, nieprawidłowe kody walut, nadmierne kwoty, niebezpieczne kategorie/opisy; limit listy jest ściśle walidowany.
- Automation: parser CSV działa z strict=True i zgłasza błędy składni CSV.
- Analytics: lokalny agregator snapshotów CRM, projektów, produktów, księgi i podziału zysku, bez ujawniania danych kontaktowych.
- Testy lokalne: wymagane pełne CI dla tego commita; nie deklaruję jeszcze zaliczenia.
- Brak wdrożeń produkcyjnych, kontaktu z klientami, płatności, aktywacji modeli i zmian w master.

- Added an end-to-end BaseAgent regression test proving malformed model-generated JSON is audited without persisting payload content.
- Verification: pending CI on the resulting commit.

- Pre-dispatch malformed tool-call JSON and non-object argument payloads are now recorded as privacy-preserving denial events before the model receives a sanitized error.
- Verification: pending CI on the resulting commit.

- Compatibility hardening: AgentEngine audit wiring now uses capability detection and preserves custom agents that do not expose a ToolExecutor.
- Verification: pending CI on the resulting commit.

## 2026-12-20 — Shared audit wiring across agent entrypoints
- AgentEngine now wires its own AuditLog into its ToolExecutor by default when no explicit audit sink exists. CLI and standalone worker agents therefore use the same pre-operation tool intent/denial audit and fail-closed semantics.
- Desktop interactive and scheduler engines opt out of automatic injection; DesktopRuntimeController attaches the verified log only after the Security integrity check and detaches it after successful Security shutdown.
- Added regression tests for default wiring, desktop deferral and option validation.
- Verification: pending CI on the resulting commit.

- Security audit now records rejected tool attempts with only a safe bounded tool identifier and exception class; arguments and malformed names are not persisted. run_python rejection is explicitly audited.
- Verification: pending CI on the resulting commit.

## 2026-12-20 — Complete model-tool access audit
- Expanded verified desktop Security audit injection to every registered model-callable tool: file listing, reads, writes and validation.
- A minimal tool.execution.intent event is appended before tool execution. It contains only registry tool name and risk class; no arguments, paths, prompts or file contents.
- If the audit store fails, every registered model-tool operation is blocked, including reads and validation. Standalone ToolExecutor remains unchanged when no audit log is injected.
- Added regression tests for validation/read audit coverage, metadata privacy and fail-closed audit failure.
- Verification: pending CI on the resulting commit.

- Shutdown hardening: if the Security stop event cannot be persisted, the audit dependency remains attached to agent executors; the runtime's existing failed-stop behavior keeps Security marked running. Added a failure regression test.

## 2026-12-20 — Desktop Security-to-tool audit integration
- Connected the desktop Security module's verified hash-chained audit log to tool executors owned by interactive and scheduled AgentEngine instances.
- Agent write_file calls record a minimal tool.workspace_write.intent event before changing the workspace. Audit details contain only the tool name and risk class; neither paths nor file contents are stored.
- If audit persistence fails, the workspace mutation is blocked. Read-only and validation tools do not emit workspace-write intent events.
- Security shutdown detaches the audit dependency so a stopped desktop runtime does not leave stale wiring behind. Standalone ToolExecutor behavior remains backward-compatible when no audit log is injected.
- Added tests for audit privacy, fail-closed writes, read-only behavior, runtime injection/detachment and integrity-gate failure.
- Verification: pending CI on the resulting commit. No local execution is claimed in this connector-only environment.

## 2026-12-20 — Event journal macOS CI follow-up
- macOS Python 3.12 and 3.13 CI ran the full suite and exposed two issues (656 passed, 2 failed, 11 skipped): the nested payload assertion inspected an event correctly evicted by bounded history, and publish wrapped the explicit closed-journal lifecycle error.
- Moved the nested payload fixture to the retained event and preserved the explicit closed-journal error before the generic fail-closed persistence wrapper.
- Re-run all CI matrices before considering the event journal verified.

## 2026-12-20 — Event journal CI correction
- GitHub Actions exposed four failures in the optional SQLite event-journal tests on Python 3.12 and 3.13: missing immutable-payload thaw helper, an unwrapped persistence exception, and a mismatched Polish assertion phrase.
- Added recursive thawing for mapping/tuple payloads before JSON persistence and made publication fail closed with a stable sanitized RuntimeError if any persistence implementation fails.
- Corrected the assertion to match the constructor's existing message. Full CI rerun is required; this is not yet considered verified.

# Astra AI — Project State

## 2026-12-20 — Optional SQLite event journal
- Extended `core.event_bus.EventBus` with an opt-in bounded SQLite journal. Default construction remains in-memory only and does not create files or databases.
- The journal persists event identity, type, timestamp, correlation ID and JSON payload before subscriber dispatch; a failed write aborts dispatch and does not add the event to in-memory history.
- Restores the newest bounded history on startup, supports event-name filtering, uses SQLite full synchronous commits, rejects symlink paths, and applies owner-only permissions to newly created POSIX journal files.
- Added close/context-manager lifecycle and tests for restart recovery, retention, filtering, write-failure fail-closed behavior, invalid paths, permissions and lifecycle.
- This is history/audit persistence only, not a durable delivery queue: there are no retries, consumer offsets or at-least-once guarantees. The journal is not enabled by default.
- Verification: awaiting GitHub Actions for this exact commit. No local execution is claimed in this connector-only environment.

# Astra AI — Project State

## 2026-12-20 — Desktop local control-plane wiring and compatibility boundary
- The desktop-owned `LocalStorefrontServer` now wraps its existing storefront WSGI app with `LocalControlPlaneApp`, so the local desktop server exposes the same read-only `/api/v1/status`, `/api/v1/modules`, and `/api/v1/health` endpoints as the other local server entrypoint.
- Added real HTTP integration coverage for desktop startup/idempotent start/stop, storefront health and HTML, loopback-only binding, occupied ports, IPv6 loopback when available, control-plane read-only methods and module inventory.
- Moved the 16 KiB request-body guard behind the control-plane route check. It applies only to the three versioned control-plane endpoints and does not change legacy storefront request handling. Added a downstream regression test for a larger legacy request.
- Commits: `6b380b9b15a789d3de2cb5c8595f2b8132455341`, `ef104fe51436cc6b3a8d930d8367939a8126008e`, `80717bc92db7a94ffa41d488af8c4fa2516ca5c7`, `dc9a072f9aca2dc29cd6ffa4a7b9d242677925c7`.
- Verification status: GitHub Actions runs for exact HEAD `dc9a072f9aca2dc29cd6ffa4a7b9d242677925c7` were created (Astra tests, macOS compatibility, Windows installer) but currently report `pending` with no jobs exposed yet. No test result for this HEAD is claimed; local execution is not available through the current GitHub connector-only runtime.
- No production deployment, live payment, model activation, BOS exercise or merge to `master` occurred.


## 2026-12-19 — Bounded core event bus and error contracts
- Added `core.event_bus.EventBus`: bounded in-memory event history, subscriber count, payload size, immutable JSON event payloads, correlation IDs, handler failure isolation and thread-safe subscription changes. No durability/retry guarantee.
- Added `core.exceptions` and `core.error_handler` with stable safe error codes and retryability metadata. The task engine persists only the safe error code rather than raw exception details.
- Hardened `AgentEngine` task input length/type and repair attempt bounds. Model tool schemas now come from the same registry used by the executor; raw tool exception messages are no longer returned to the model.
- Added tests for event dispatch, immutability, size limits, handler failures, error classification, task engine limits and tool schema consistency.
- Current HEAD CI has not yet completed. No local execution of the current HEAD test suite is claimed.


## 2026-12-19 — Read-only local control plane API
- Added `LocalControlPlaneApp` exposing read-only `GET/HEAD /api/v1/status`, `/api/v1/modules`, and `/api/v1/health` endpoints. The wrapper passes other paths to the existing storefront/API app.
- Local server bind is restricted to loopback; status reports `remote_requested` when `AI_ENABLED` is set and does not claim successful provider configuration. Health failures are sanitized as 503.
- Added `tests/test_api.py` covering read-only methods, payload bounds, malformed paths, status/module/health payloads, HEAD semantics, downstream pass-through and loopback binding.
- GitHub Actions for the current commit is pending; no local test execution was available in this connector-only environment.


Updated: 2026-12-19

## Current authoritative snapshot
- Repository: `Shvvit/ai-agent`.
- Shared working branch: `work/pc-first-no-model`.
- `master` remains unchanged; no merge was performed.
- Current stage: Astra City foundations. The 14-domain inventory is in `core/module_catalog.py` and `docs/MODULE_CATALOG.md`; most domains remain partial and AI Gateway is disabled by default.
- Local project memory has been expanded with bounded RAM conversation memory, SQLite project memory facades and deterministic lexical retrieval.
- Scheduler lease heartbeat test now waits for an observed lease renewal instead of relying on a fixed 60 ms sleep; CI passed on commit `80fc4ba1eb66fb66a647d58b87a6411307092f74`.
- Added read-only local control-plane routes: `GET /api/v1/status`, `GET /api/v1/modules`, `GET /api/v1/health`. These are wrapped around the existing local API and remain accessible only through its loopback-only server. Mutating methods are rejected; request path/body sizes are bounded and responses use `Cache-Control: no-store`.
- Added roadmap, configuration and troubleshooting documentation.

## Verification
- Baseline CI on `80fc4ba1eb66fb66a647d58b87a6411307092f74`: Astra tests, macOS compatibility and Windows installer workflows succeeded.
- The control-plane API has focused local tests for the module inventory, status/health routes, method rejection, oversized requests and malformed paths.
- Full CI for the latest control-plane commit is pending; do not call this stage complete until all workflows pass on the final commit.
- No physical-PC acceptance, cloud production E2E or production restore rehearsal is claimed.

## Safety boundaries
- `AI_ENABLED=false`; no model API request, local inference, Ollama or additional model was activated.
- Stripe Live, payments, transfers, paid services, external outreach and production deployment remain off.
- No private customer data or secrets were added to source files.
- BOS remains a separate future stage and was not run.
- No production service was changed; no merge to `master`.

## Known gaps
- The module catalog is descriptive, not a universal runtime kill switch for all legacy entrypoints.
- Most of the 14 domains remain partial; consult `docs/MODULE_CATALOG.md` and `docs/ROADMAP.md`.
- Browser/GUI automation, full app/store generation, automatic updater/rollback, cloud production E2E and full restore rehearsal remain outstanding.

## Next stage
Wait for all CI workflows on the latest commit. Do not start BOS or another stage until the user explicitly requests it.


## 2026-12-20 — Optional project-memory TTL
- Added a backwards-compatible SQLite migration for nullable `project_memory.expires_at`; existing records remain non-expiring.
- Added optional TTL to `MemoryManager.remember_project` and `LongTermMemory.remember` (1 second to 10 years). Invalid booleans, floats, strings, zero/negative and over-limit values are rejected.
- Expired records are physically removed from the queried project during search; `WorkspaceStore.purge_expired_memory` provides explicit cleanup. No default TTL is imposed and conversations are not automatically persisted.
- Added tests for expiry, preservation of non-expiring records, invalid input and migration from the pre-TTL schema.
- Local Python 3.13 suite: 654 passed, 9 skipped. `compileall`, Node syntax checks and Bash syntax checks passed. Local package build and `pip-audit` were blocked because this runtime has no network and the packages are unavailable. Cross-platform CI for this exact commit is pending/not yet available.
- Implementation commit: `e87112c438de5f85eb0b2affa26d25be9e6163ef`. Shared branch remains `work/pc-first-no-model`; no master merge.
- No production deployment, payment, AI activation, outreach, BOS or master merge.


## 2026-12-20 — Explicit module lifecycle runtime
- Added `core.module_runtime.ModuleRuntime` on the shared working branch. It accepts only explicitly supplied start/stop adapters and has no import-time, discovery, network, worker or persistence side effects.
- Implemented dependency-first startup, idempotent starts, rollback of dependencies started by a failed operation, dependent-aware stop/disable, fail-closed stop handling, explicit failed-state recovery, and bounded secret-free health snapshots.
- Added lifecycle tests for ordering, idempotency, disabled/planned modules, missing adapters, startup rollback, dependent protection, stop failures, recovery and diagnostics.
- Commits: `103f29dd0876b29bf9fb5d05c5d582949b2de3fb`, `ef7f21724e06b77e64892b90d19ef2f3fa2e38b7`, `dbd97a71e1c10fa36a47d65a55a705d7c6456b99`, `ffaa1e431960d753c9166b81000b26e352c88aa9`, `e81f5bcfe6bd45c946eccb020ad985f2702bfd93`.
- Verification: GitHub Actions for the latest commit must complete before this runtime is considered tested. No local execution is claimed for the current GitHub connector-only workspace.
- Limitation: runtime state is in-memory and only governs callers that explicitly use it; it is not yet wired as a universal kill switch across all legacy application entrypoints.
- No AI provider, model API, Stripe Live, payments, production deployment, external outreach, BOS or master merge.

- Additional hardening: a failed adapter start now invokes best-effort local cleanup. If cleanup also fails, runtime retains `failed` and reports only `start_cleanup_failed`; retry is blocked until explicit `reset_failed`. Regression coverage added.


## 2026-12-20 — Desktop runtime composition and worker lifecycle
- Added `apps/desktop/runtime.py` as the desktop composition root for explicit Core, Security and Automation adapters. Core owns the bounded SQLite event journal; Security verifies the hash-chained audit log before worker startup; Automation owns the actual scheduler worker thread.
- `SchedulerWorker` now emits bounded lifecycle, batch-completion and polling-failure events. Failure event payloads contain only the exception type, never raw exception text or job payloads. Event publication failures do not terminate the worker.
- Desktop shutdown now stops Automation through the module runtime, then Security and Core in dependency order. A worker timeout preserves its `running` state and prevents dependent services from being stopped; the desktop does not claim successful shutdown.
- Added optional runtime injection to the local control-plane wrapper and `GET/HEAD /api/v1/runtime`. The route returns a read-only health snapshot only when a real runtime is injected; otherwise it returns a generic 503. Existing server entrypoints and storefront routes remain compatible.
- Added tests for startup ordering, audit-integrity fail-closed behavior, worker shutdown timeout/recovery, event emission and sanitization, runtime endpoint behavior, and real HTTP wiring.
- Local verification on the source snapshot: 680 passed, 9 skipped. Cross-platform CI for the new commit is required before this integration is considered verified on the branch.
- No model API, Stripe Live, payments, production deployment, external outreach, BOS or master merge.


## 2026-12-20 — Task lifecycle event integration
- `AgentEngine` now supports an explicitly injected EventBus and emits safe start/completion/verification-failure/failure metadata. No task prompt, answer, customer content or raw exception message is included in event payloads.
- Desktop Core composition injects the same EventBus into interactive and scheduled AgentEngine instances, connecting actual task execution to the bounded local event journal. Event publication is best-effort and does not alter task execution outcomes.
- Added regression tests for successful and failed task lifecycle events and payload privacy.


## 2026-12-20 — Event journal backup and thread-safety corrections
- Moved the desktop EventBus journal into the existing `astra.db` as a bounded `event_journal` table instead of creating a separate SQLite file. The existing online SQLite backup/restore path therefore includes the event history without adding another backup target.
- Runtime integration exposed SQLite's default thread-affinity: the scheduler worker could not write to the journal connection created by the desktop main thread. Enabled cross-thread use of the single connection under EventBus's existing lock and added concurrent publish/restart-recovery regression coverage.
- Added a regression assertion that a consistent database backup contains retained runtime events.


## 2026-12-20 — Desktop runtime diagnostics and operator lifecycle controls
- Added a real Diagnostics tab backed by `DesktopRuntimeController.health()` and its current EventBus history. It displays module state, enabled flags, stable error codes, and up to 20 event timestamps/names; payloads and task/customer content are never rendered.
- Added explicit local desktop start/stop controls for the existing Core, Security and Automation runtime. No HTTP mutation route was added.
- Hardened normal shutdown ordering: the local storefront HTTP server is stopped before runtime dependencies. If either stop cannot be confirmed, the desktop remains open for recovery instead of destroying the UI while a managed service may still be alive.
- Added tests for diagnostics privacy, unavailable runtime handling, exposed operations and stop/restart lifecycle.
- Current branch head before this change: `2314c1d1053f9a3c1d9c2cfa4f110d11d98ba725`; CI verification for this change is required before considering this slice complete.


- Diagnostics UI follow-up: guarded empty Treeview clearing because Tk's `delete` command requires at least one item; added a regression test with strict empty-tree semantics.

- Diagnostics UI formatting follow-up: corrected newline escapes in runtime/shutdown status messages.

- Startup now refreshes the Diagnostics tab immediately after real runtime startup. Added shutdown-order tests proving HTTP server shutdown precedes runtime shutdown and uncertain outcomes leave the desktop open.


## 2026-12-20 — Tool audit risk classification correction
- CI exposed that the two validation tools inherited the registry's `read_only` default risk label even though the audit contract and tests distinguish validation from ordinary reads.
- Explicitly classified `validate_python_syntax` and `validate_static_html` as `validation`; added a registry regression test for both tools.
- Clarified in security and architecture docs that risk labels are audit metadata, not authorization grants.
- Verification: pending CI for this corrective commit; prior CI on `e0f02760e07fbbbbdd1294570ae0c6219fc52625` had exactly this one test failure across macOS, Ubuntu and Windows; cloud integration passed.


## 2026-12-20 — Per-agent tool authorization and approval gate
- Added `ToolPermissionPolicy` to enforce registry risk classes. Read-only and validation operations are permitted; workspace writes require explicit one-operation approval.
- Interactive desktop approval is marshalled to the Tk main thread through a bounded queue (8 requests), with a 120-second timeout and deny-on-error/full-queue behavior. The prompt shows only workspace-relative path, byte count and SHA-256 digest.
- Desktop interactive policies require an attached audit sink; after Security stops or audit detaches, writes fail closed. Scheduled worker has no approval callback and cannot write workspace files.
- Added regression coverage for allow/deny paths, no-audit behavior, policy configuration, and sandbox capability denial.
- Verification: pending CI and full-suite run for the commit.


## 2026-12-20 — Default agent policy wiring
- AgentEngine now installs a deny-by-default ToolPermissionPolicy when a model-callable ToolExecutor has no explicit policy.
- CLI and standalone worker agents therefore cannot write workspace files without an explicit approval integration; the interactive desktop's explicit callback policy is preserved.
- Added regression tests for default denial and preservation of explicit desktop policy.
- Verification on exact source artifact for commit `d1b96bbe289614503c167ff89f71cf29f89b86b5`: `python -m compileall -q .` passed; full suite `718 passed, 9 skipped` in 6.91s. GitHub Actions for Ubuntu, Windows, macOS and installer are still running/queued; no CI failure has been reported at this checkpoint.

- Added an explicit approval-decision audit event before workspace writes; if persisting the approval event fails, the write is blocked. Regression test added.


## 2026-12-20 — Serializacja uruchomień agentów i limity payloadów
- `AgentManager` rezerwuje jeden slot wykonania pod blokadą przed wywołaniem runnera; równoległe wywołania są odrzucane zamiast konkurować o wspólną historię `BaseAgent`.
- `disable()` odmawia wyłączenia agenta z aktywnym zadaniem. Slot jest zwalniany w `finally` również po wyjątku runnera.
- Zadania ograniczono do 256 KiB UTF-8, a wyniki do 1 MiB UTF-8; nieprawidłowy Unicode jest odrzucany.
- Dodano testy współbieżności, próby wyłączenia podczas wykonania, odzyskania slotu po wyjątku i limitów danych.
- Testy CI dla tego commita są wymagane przed uznaniem pakietu za ukończony. Nie dodano kolejkowania, automatycznych retry, wieloagentowej orkiestracji ani timeoutu runnera.


## 2026-12-20 — Trwała bramka wstrzymania wykonywania
- Dodano `security.execution_gate.ExecutionGate`, współdzielony przez `AgentEngine` i `PersistentScheduler` w istniejącej bazie SQLite.
- `/execution-stop` blokuje przyjmowanie nowych zadań agentów i nowych partii harmonogramu; `/execution-resume` wymaga dokładnego potwierdzenia `RESUME`.
- Bramka domyślnie jest otwarta, stan utrzymuje się po restarcie i odmawia działania przy błędzie odczytu/zapisu bazy.
- Nie przerywa zadań już wykonywanych, nie jest kill-switchem procesów i nie blokuje niezależnych ręcznych operacji CRM/Finance/backup.
- Dodano testy trwałości, walidacji bool, fail-closed, blokady task admission oraz braku claimów harmonogramu. CI dla nowego commita wymagane.


## 2026-12-20 — Sterowanie bramką wykonywania z desktopu
- Zakładka Diagnostyka pokazuje stan wspólnej bramki przyjmowania zadań.
- Dodano lokalne, potwierdzane przyciski wstrzymania i wznowienia; wznowienie wymaga dokładnego tekstu RESUME.
- Kontroler desktopu odczytuje stan z tej samej bazy SQLite co CLI i worker. Test integracyjny sprawdza widoczność zmiany stanu.
- Testy CI dla tego commita wymagane.


## 2026-12-20 — Role specjalistyczne i sekwencyjna orkiestracja
- Dodano jawne materializowanie siedmiu ról specjalistycznych z tym samym modelem i ToolExecutor co agent bazowy; bez dodatkowego modelu i bez aktywacji przy UnconfiguredModel.
- `AgentManager.run_sequence()` preflightuje 1–3 unikalne role i wykonuje je sekwencyjnie, blokując przeplatanie i zmiany stanu w trakcie sekwencji.
- Dodano `AgentOrchestrator`, ograniczony raport wyników i komendy CLI `/agents`, `/agent-enable`, `/agent-disable`, `/orchestrate`.
- Dodano testy materializacji, współdzielenia modelu, blokady przy offline, kolejności, preflightu i odzyskiwania po błędzie.
- CI commit `a4f6651` zakończone sukcesem: Ubuntu/Windows/macOS Python 3.12/3.13, cloud integration, package smoke/audit i Windows installer smoke.


## Korekta opisu orkiestracji agentów
- Doprecyzowano, że `run_sequence()` i `AgentOrchestrator` są sekwencyjne i nie pozwalają na przeplatanie z innym uruchomieniem tego samego rejestru.
- Równoległe wykonywanie, osobne modele i niezależne zestawy narzędzi nie zostały wdrożone.


## 2026-12-20 — Wzmocnienie sandboxa i środowiska
- Zabezpieczono znaczniki własności sandboxów: odczyt bez podążania za symlinkiem tam, gdzie wspierane, `fstat`, regularny plik, limit 4 KiB, ścisły schemat i skończony dodatni timestamp.
- Cleanup odrzuca niefinitywne zegary; operacje tworzenia/cleanup/limitu są serializowane blokadą per instancja managera.
- Środowisko ma stały PATH, allowlistę zmiennych ASTRA_JOB_*, limity nazw i wartości w bajtach UTF-8 oraz odrzucanie znaków sterujących.
- Executor waliduje typy uprawnień i callbacku zgody. Limit pojemności nadal nie jest globalny między procesami; backend wykonania nadal wyłącznie Linux bubblewrap/prlimit.
- Dodano testy wyścigu limitu, znaczników, zegara, PATH, zmiennych i typów wejściowych. CI dla nowego commita wymagane.


## 2026-12-20 — Potwierdzenie CI pakietu sandbox
- Commit `4f5e122` przeszedł Ubuntu/Windows/macOS Python 3.12/3.13, cloud integration, package smoke/audit oraz Windows installer build/smoke.
- Zestawy testów: Ubuntu 809 passed / 9 skipped; Windows 797 passed / 21 skipped; macOS 807 passed / 11 skipped.


## 2026-12-20 — Utwardzenie QA statycznych stron
- QA odrzuca zewnętrzne obrazy, arkusze CSS, fonty, media, zewnętrzne referencje SVG oraz formularze i kontrolki bez backendu. Pozwala na bezpieczne linki HTTPS i kotwice lokalne.
- Inspektor otwiera plik przez deskryptor, używa `O_NOFOLLOW`/`O_NONBLOCK` tam, gdzie wspierane, sprawdza regularny typ przez `fstat` i ogranicza odczyt do 2 MiB.
- Dodano regresje dla zewnętrznych zasobów, formularzy, symlinków, katalogów i FIFO. CI dla nowego commita wymagane.


## 2026-12-20 — Dead-letter dla automatyzacji
- Dodano `max_attempts` (1–20, domyślnie 8), stan dead-letter i bezpieczne zakończenie retry po ostatniej próbie.
- Zadania dead-letter są wyłączane, zwalniają lease i nie są automatycznie claimowane ponownie.
- Dodano `list_dead_letters()`, `retry_job()` oraz komendy CLI `/dead-letters` i `/job-retry`.
- CI dla nowego commita wymagane.


## 2026-12-20 — Utwardzenie danych CRM
- Dodano odrzucanie znaków sterujących w nazwie firmy, potrzebie, kontakcie, źródle i opisach zdarzeń CRM.
- Walidacja URL źródła bezpiecznie obsługuje błędne authority/IPv6 i porty poza zakresem.
- Walidowane są identyfikatory leadów przed operacjami historii i aktualizacji.
- Dodano testy regresji dla ESC/NUL/DEL, błędnych URL i typów identyfikatora. CI dla nowego commita wymagane.


## 2026-12-20 — Ochrona zakresu agregatów finansowych
- FinanceStore ustawia WAL poza transakcją i rozpoczyna jawnie BEGIN IMMEDIATE, aby odczyt limitu i zapis były atomowe także między instancjami.
- Suma wpływów i wydatków jest ograniczana osobno do zakresu signed 64-bit dla każdej waluty i rodzaju wpisu.
- Treasury oblicza wynik jako różnicę dwóch bezpiecznych agregatów zamiast sumy signed w SQLite.
- Bazy legacy z agregatem powodującym overflow są odrzucane fail-closed.
- Dodano testy graniczne, współdzielonej bazy i skrajnych kwot; wymagane pełne CI.


## 2026-12-20 — Punkt wznowienia: Product Factory wieloplikowa

- Zweryfikowany branch: `work/pc-first-no-model`; bazowy HEAD: `0131a0f5d0109c07cfae6fca9592f91722fdbec0`. `master` nietknięty.
- Dla tego HEAD zakończyły się sukcesem trzy workflow: Astra tests (`50680582739`), macOS compatibility (`50680582721`) i Windows installer (`50680582744`).
- Historia automatyzacji nie zawiera wcześniejszego ukończonego wyniku do doliczenia.
- Następny blok funkcjonalny: paczki Product Factory z wieloma plikami. Aktualny generator tworzy pojedynczy `index.html`; aktualny weryfikator dopuszcza wyłącznie `index.html`, `HANDOVER.md` i `manifest.json`. Nie ma jeszcze CSS/JS/assets jako osobnych plików.
- Zakres: ograniczony zestaw HTML/CSS/JS/lokalnych assetów, limity liczby i rozmiaru, manifest SHA-256, weryfikacja bez rozpakowywania do workspace, zakaz zewnętrznych referencji, ścisła ochrona traversal/symlink/duplikatów/ZIP bombs oraz kompatybilność ze starym formatem.
- Testy: happy path, brakujące/dodatkowe/duplikaty, traversal, symlinki, szyfrowanie, limity i kompresja, hash/manifest, zewnętrzne URL-e w HTML/CSS, niedozwolone rozszerzenia, CRC i regresja starej paczki.
- Nie zwiększono licznika 10/10: w tym wykonaniu nie wdrożono ani nie przetestowano nowej funkcji. Ten wpis jest punktem wznowienia, nie ukończeniem bloku.
- Następny krok: implementacja w `business/pipeline.py` i `business/quality.py`, testy integracyjne/security, aktualizacja CLI/katalogu/architektury/roadmapy, pełne CI dla końcowego commita.


## 2026-12-20 — Wznowienie kolejki i kontrola CI (wykonanie 2)
- Potwierdzony HEAD gałęzi roboczej przez uruchomienia push: `05a91c96bca35c81b8911be86ffa18440df5174c`; oba workflow wskazują `work/pc-first-no-model`. `master` nie był modyfikowany.
- Skorygowano rozbieżność poprzedniego punktu wznowienia: wpis poniżej wskazywał stary bazowy HEAD `0131a0f`, natomiast aktualna gałąź zawiera już commit dokumentacyjny `05a91c9`. Nie jest to ukończony blok funkcjonalny.
- Dla HEAD `05a91c9` Astra tests run `50682980882` i macOS compatibility run `50682980869` nadal były `in_progress` podczas kontroli; test suite Ubuntu 3.12 zakończony sukcesem, Ubuntu 3.13 i Windows 3.12/3.13 oraz cloud integration były w toku. Nie uznawać CI za zaliczone.
- Historia automatyzacji: poprzedni wynik to raport częściowy bez implementacji Product Factory; bieżące wykonanie jest drugim przebiegiem kolejki. Nie naliczono żadnego milestone.
- Potwierdzony kontrakt źródłowy: `business/pipeline.py` zawiera dotychczasowy generator i weryfikator jednoplikowego ZIP; `business/quality.py` ma inspektor HTML dla statycznego artefaktu. Katalog Fabryki Produktów pozostaje `partial`.
- W tym wykonaniu nie zapisano kodu funkcjonalnego ani testów wieloplikowych. Dostępny interfejs repozytorium w tym środowisku pozwala odczytywać i zapisywać pliki GitHub, ale nie udostępnia lokalnego checkoutu/uruchomienia pytest; nie wolno deklarować testów, których nie wykonano.
- Następny krok bez zmiany zakresu: pobrać cały kontrakt metod `generate_landing_page`, `run_static_qa`, `create_delivery_package`, `verify_delivery_package` i ich testy z aktualnego branch; przygotować atomowy zestaw zmian (nowy moduł walidacji manifestu/ZIP, integracja pipeline/QA, testy i dokumentacja), następnie uruchomić i naprawić pełne CI dla nowego HEAD. Nie podnosić licznika 10/10 przed zielonym CI i testami security.


## 2026-12-20 — Weryfikacja CI punktu wznowienia (wykonanie 3)
- Aktualny branch HEAD potwierdzony: `1d7008002e1ad334a33931c4e4c15726a0e28177` (`work/pc-first-no-model`).
- CI dla dokładnego HEAD zakończyło się sukcesem: Astra tests run `50683334618` (Ubuntu Python 3.12/3.13, Windows Python 3.12/3.13 oraz cloud-integration — wszystkie joby success) i macOS compatibility run `50683334628` (Python 3.12/3.13 — oba success).
- Weryfikacja CI zamyka niepewność zapisaną w poprzednim punkcie wznowienia. Nie oznacza implementacji wieloplikowej Product Factory: `business/pipeline.py` nadal zawiera istniejący kontrakt jednoplikowy/obecny ZIP handover, a `business/quality.py` sprawdza statyczny HTML.
- Milestone bez zmian; nie naliczono funkcjonalnego bloku. Nie wykonano testów lokalnych w tym środowisku.
- Następny krok: pobrać komplet istniejących testów pipeline i QA, zaprojektować kompatybilny schemat v2 oraz implementować wieloplikowy pakiet w osobnym module z walidacją ZIP/ścieżek/manifestu; integrować dopiero z testami bezpieczeństwa i regresji, a następnie wymagać pełnego CI nowego HEAD.


## 2026-12-20 — Weryfikacja końcowego CI poprzedniego wykonania (wykonanie 4)

- Ponownie sprawdzono historię automatyzacji: poprzedni ukończony raport (wykonanie 3) wskazywał commit `7200a2ebcd70c6eeff72456495aa5587747c55cc` i dwa oczekujące workflow.
- GitHub Actions dla dokładnego SHA `7200a2ebcd70c6eeff72456495aa5587747c55cc` zakończyły się sukcesem: Astra tests run `50684133625` oraz macOS compatibility run `50684133649`.
- Potwierdzone joby Astra tests: Ubuntu Python 3.12 i 3.13, Windows Python 3.12 i 3.13 oraz cloud integration — wszystkie `success`. macOS Python 3.12 i 3.13 — oba `success`. Kroki kompilacji, test suite, build/smoke pakietów i audit dependencies zakończyły się sukcesem.
- Jest to potwierdzenie CI istniejącego commita, nie nowy blok funkcjonalny. Nie ma podstaw do podniesienia licznika milestone.
- Bieżący kod nadal obsługuje jednoplikowy artefakt strony oraz paczkę handover v1; wieloplikowa Product Factory v2 pozostaje niezrealizowana. Katalog modułów pozostaje `partial`.
- W tym środowisku GitHub connector udostępnia odczyt/zapis plików i wyniki Actions, ale nie lokalny checkout ani wykonanie pytest. Nie wysłano nieprzetestowanego kodu produkcyjnego.
- Następny krok bez zmiany kolejki: uzyskać środowisko z checkoutem gałęzi i możliwością uruchomienia testów; następnie wdrożyć wersjonowany manifest wieloplikowy, wspólną walidację ścieżek/rozszerzeń/limitów, strumieniową kontrolę ZIP bez ekstrakcji, regresje security i zgodność v1. Dopiero potem pełne CI dla nowego commita.
- `master` nie był zmieniany; brak merge, wdrożeń, płatności, aktywacji usług i kontaktu z klientami.


## 2026-12-20 — Ochrona typów wpisów ZIP w paczkach przekazania
- BusinessPipeline.verify_delivery_package sprawdza typ pliku zapisany w atrybutach Unix ZIP i odrzuca symlinki oraz pliki specjalne; archiwa bez typu Unix i zwykłe pliki pozostają zgodne.
- Dopuszczono wyłącznie metody STORE/DEFLATE, aby nie uruchamiać nieoczekiwanych dekoderów i zwracać kontrolowany błąd dla nieobsługiwanych metod.
- Dodano testy regresji dla symlinka ZIP oraz ZIP-LZMA. Nie ma ekstrakcji wpisów na dysk.
- Nie wykonano testów lokalnych: dostępny konektor GitHub pozwala modyfikować repozytorium i obserwować CI, ale nie udostępnia checkoutu ani lokalnego interpretera.
- Zakres nie zamyka kolejnego bloku: wieloplikowy generator/manifest/asset pipeline pozostaje niezrealizowany; moduł Product Factory nadal partial.


- CI dla f287be5: Ubuntu Python 3.13 wykonało 895 testów pozytywnie i 9 pominiętych; jeden nowy test ZIP-LZMA miał błędny regex oczekiwanego komunikatu. Produkcyjny verifier poprawnie odrzucił kompresję, ale test oczekiwał innej odmiany gramatycznej. Poprawiono regex; nie uznajemy zmiany za zweryfikowaną do czasu zielonej macierzy dla poprawionego HEAD.


## 2026-12-20 — Ograniczony odczyt artefaktu podczas przejść QA Product Factory
- Przejścia produktu do `ready` i jawnie zatwierdzonego `delivered` nie używają już nieograniczonego `Path.read_bytes()` do wyliczenia SHA-256.
- Oba przejścia odczytują zwykły plik przez wspólny helper z limitem 2 MiB, odrzuceniem symlinków/plików specjalnych i kontrolą tożsamości deskryptora; porównują bajty przed i po inspekcji HTML.
- Dodano test integracyjny potwierdzający użycie bounded readera dla obu przejść stanu.
- Weryfikacja CI dla nowego commita wymagana; brak deklaracji ukończenia przed wynikami macierzy.
