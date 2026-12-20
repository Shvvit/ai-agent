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
- Dodano bezpieczny odczyt metadanych zadania po kanonicznym UUID; podgląd CLI celowo nie wyświetla payloadu.
- Dodano zmianę interwału z walidacją zakresu, atomową aktualizacją i blokadą aktywnych dzierżaw oraz zadań dead-letter.
- Dodano anulowanie wyłącznie wstrzymanych zadań bez aktywnej dzierżawy; operacja nie przerywa pracy w toku.
- CLI: `/job-show`, `/job-pause`, `/job-resume`, `/job-reschedule`, `/job-cancel`; istniejące `/job-retry` pozostaje jedyną drogą wznowienia dead-letter.
- Dodano testy walidacji UUID, interwałów, aktywnych dzierżaw, dead-letter, anulowania i brakujących rekordów.
- Testy lokalne nie zostały uruchomione w tej sesji; wymagane pełne CI dla końcowego commita.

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
- Decyzja i wpis historii CRM (`proposal.approved`/`proposal.rejected`) są zapisywane w tej samej transakcji SQLite.
- Decyzja jest wyłącznie lokalnym stanem przeglądu; nie wysyła oferty, nie podpisuje umowy, nie tworzy płatności i nie przesuwa środków.
- Pełne CI dla nowego HEAD pozostaje wymagane; testy lokalne nie zostały uruchomione w tej sesji.

## 2026-12-20 — Fail-closed rate limiting formularza zamówień
- Zastąpiono podatny na churn klientów limiter formularza wspólnym SlidingWindowRateLimiter.
- Dodano twardy limit 4 096 kubełków i odrzucanie nowych kluczy zamiast usuwania aktywnych limitów.
- Dodano regresje dla wyczerpania pojemności, wygaśnięcia kubełków i błędnego zegara.
- Dokumentacja wyjaśnia ograniczenie procesu lokalnego i wymóg ochrony rozproszonej przed publicznym uruchomieniem.

## 2026-12-20 — Granice agregatów Finance/Treasury
- Atomowe BEGIN IMMEDIATE przy zapisie księgi zapobiega wyścigom między instancjami.
- Dodano limit sum wpływów i wydatków do signed 64-bit per waluta/rodzaj.
- Treasury liczy zysk jako różnicę oddzielnie ograniczonych sum.
- Testy obejmują granice SQLite, współdzieloną bazę i skrajne wpływy/wydatki.

## 2026-12-20 — Utwardzenie wejścia CRM
- Odrzucono znaki sterujące w polach leada i historii aktywności, aby uniknąć wstrzykiwania sekwencji terminala.
- Wzmocniono walidację URL źródłowych, w tym składnię authority i zakres portu.
- Dodano testy dla błędnych typów identyfikatorów i złośliwych znaków sterujących.

## 2026-12-20 — Ograniczone retry i dead-letter automatyzacji
- Zadania mają max_attempts, po których trafiają do dead-letter i nie są automatycznie ponawiane.
- Operator może sprawdzić dead-letter i jawnie ponowić zadanie; ponowienie resetuje licznik i ustawia natychmiastowy termin.
- Dodano regresje dla wyczerpania prób, bezpiecznego zwolnienia lease i retry operatora.

## 2026-12-20 — Ścisła walidacja zgód sandboxa
- ManagedExecutor wymaga callbacku zwracającego literalne `True`; wszystkie inne wartości są odrzucane.
- Token zgody ma ścisły typ, limit 256 znaków i nie może zawierać białych ani sterujących znaków.
- Wyjątki callbacku są zamieniane na bezpieczną odmowę bez ujawniania szczegółów.
- Dodano testy wartości truthy, awarii callbacku, błędnych tokenów i nieprawidłowego dostawcy.

## 2026-12-20 — Utwardzenie blokady sekwencji agentów
- Uruchomienia pojedyncze i sekwencje używają nieblokującego rezerwowania rejestru; równoległe próby są odrzucane `AgentBusyError`, a nie czekają w kolejce.
- Uporządkowano opis katalogu i dokumentacji: orkiestracja jest sekwencyjna, nie równoległa.

## 2026-12-20 — Bezpieczna współbieżność AgentManager
- Wprowadzono pojedynczy slot wykonania na instancję rejestru, aby uniknąć wyścigów we wspólnej historii BaseAgent.
- Wyłączenie agenta z aktywnym zadaniem jest odrzucane przez AgentBusyError; slot zwalnia się również po wyjątku runnera.
- Ograniczono zadania do 256 KiB UTF-8 i wyniki do 1 MiB UTF-8; niepoprawny Unicode jest odrzucany.
- Dodano regresje dla wyścigów, wyłączania w trakcie pracy, awarii runnera i limitów payloadów.

## 2026-12-20 — Weryfikacja fundamentu Astra City

- Potwierdzono sukces pełnego CI dla HEAD `aceea21cccbca3545837c6e89c063e115a238d73`: Ubuntu/Windows/macOS, Python 3.12/3.13, PostgreSQL, pakiety i audyt zależności.
- Lokalna weryfikacja pobranego artefaktu tego samego HEAD: 771 passed, 9 skipped; compileall, Node syntax i Bash syntax zakończone sukcesem.
- Dodano `docs/STAGE1_ACCEPTANCE.md` z dowodami, listą otwartych bramek i zakazem przedwczesnego oznaczania Astra City jako ukończonej.
- Bez wdrożeń produkcyjnych, aktywacji modeli, transakcji, kontaktu z klientami i zmian w `master`.

## 2026-12-20 — Zaostrzenie polityki zgód narzędzi
- Callback zatwierdzający musi zwrócić dokładnie `True`; dowolne inne wartości są odmową.
- Dane decyzji są walidowane, ograniczone do 8 KiB i przekazywane callbackowi jako odłączona kopia JSON.
- Dodano regresje dla błędnych danych wejściowych, wyjątków callbacku i prób użycia wartości truthy.

## 2026-12-20 — Korekta regresji nagłówka Host
- Naprawiono nowy test brakującego Host, aby używał publicznego wrappera WSGI i istniejącego helpera testowego.
- Odrzucane są również authority z pustym portem (`localhost:` i `[::1]:`); zaktualizowano dokumentację bezpieczeństwa.
- Pełne CI dla poprawki wymagane.

## 2026-12-20 — Testy Host dla lokalnego control-plane
- Testowy klient WSGI teraz emuluje obowiązkowy nagłówek Host, jaki dostarcza serwer HTTP.
- Dodano jawny test odrzucania żądań bez Host. Nie osłabiono walidacji produkcyjnej.

## 2026-12-20 — Ochrona loopback HTTP przed DNS rebinding
- Dodano walidację nagłówka Host na całej lokalnej warstwie WSGI, przed routowaniem do control-plane i storefront.
- Dopuszczone są wyłącznie localhost i adresy IP loopback; obce domeny, userinfo, ścieżki i błędne porty są odrzucane.
- Dodano testy negatywne i kompatybilności IPv4/IPv6.

## 2026-12-20 — Literalne i ograniczone wyszukiwanie pamięci
- Wyszukiwanie pamięci projektu escapuje metaznaki SQLite LIKE, aby wejście użytkownika nie rozszerzało zakresu dopasowania.
- Dodano walidację project_id, długości zapytania i limitu (z odrzuceniem bool) na poziomie WorkspaceStore.
- Dodano testy regresji dla `_` i nieprawidłowych parametrów magazynu.

## 2026-12-20 — Deskryptorowe operacje workspace w FileManager\n- POSIX: bezpieczne otwieranie katalogów przez dir_fd + O_NOFOLLOW, odczyt zwykłych plików przez deskryptor i fstat, zapis staging 0600 oraz atomowe os.replace względem otwartego katalogu.\n- Listowanie używa deskryptora katalogu i stat bez podążania za symlinkami; nowe katalogi otrzymują 0700.\n- Dodano testy symlinków rodzica/liścia, ochrony pliku poza workspace i uprawnień. Windows zachowuje kontrolowany fallback przenośny.\n- CI dla nowego commita wymagane przed uznaniem bloku za ukończony.\n\n## 2026-12-20 — Kolejność kontroli symlinków w strażniku ścieżek\n- Kontrola komponentów ścieżki odbywa się przed `Path.resolve()`, aby symlinki były odrzucane jawnie zamiast maskowane przez ogólny błąd wyjścia poza workspace.\n- Regresje sprawdzają komunikat odmowy dla symlinków pliku i katalogu.\n\n## 2026-12-20 — Shared workspace path guard
- Centralize relative-path, cross-platform traversal and symlink-component validation in security.path_guard.
- Keep the existing tools path API as a compatibility wrapper.
- Add regression tests for traversal, absolute paths, missing leaves and symlink components; document the remaining TOCTOU boundary.

## 2026-12-20 — Safer directory backup file opening
- Open source files through verified file descriptors instead of reopening archive paths; compare file type, size and inode identity and use O_NOFOLLOW where supported.
- Reject non-regular filesystem entries and detect size changes during streaming.
- Add a named-pipe regression test on supported platforms.

## 2026-12-20 — Installer artifact origin validation
- Validate wheel and checksum asset URLs against the expected HTTPS GitHub release path on Windows, Linux and macOS installers.
- Restrict curl protocols, including redirects, to HTTPS and cap redirects.
- Add installer contract regression tests; CI verification required.

## 2026-12-20 — Private backup publication
- Apply restrictive POSIX permissions to ZIP backup and restore staging paths before atomic publication.
- Add regression tests for archive, restored directory, and restored file permissions.

## 2026-12-20 — Infrastructure backup/restore path hardening
- SQLite backup and restore now reject symlink sources and destinations before path normalization, preventing silent operations on a symlink target.
- Private-directory ZIP backup rejects a symlink destination as well as a symlink source.
- Added regression coverage proving that symlink targets remain unchanged after rejected operations.
- Full CI for the resulting commit is required; no completion claim before the matrix passes.

## 2026-12-20 — Dalsze utwardzenie pięciu bloków Astra City
- Product Factory: licznik projektów SQL COUNT(*) bez ładowania opisów i ścieżek.
- Finance: normalizacja kodu waluty po walidacji, aby wpisy z białymi znakami nie rozjeżdżały się z podsumowaniami.
- Analytics: snapshot korzysta z dokładnego licznika projektów, nie pobiera listy rekordów.
- Testy: parser CSV sprawdzany przez konkretny wyjątek csv.Error; dodano test wydajnościowy kontraktu licznika i normalizacji waluty.
- Testy pełne CI dla najnowszego commita oczekują na wynik.

## 2026-12-20 — Pięć bloków Astra City
- Product Factory: dodano bezpieczny odczyt i aktualizację metadanych projektów bez możliwości zmiany ścieżki workspace.
- CRM: zaostrzono walidację statusów, identyfikatorów i notatek leada; usunięto ciche obcinanie nadmiarowych notatek.
- Finance: zaostrzono walidację typów kwot, walut, zakresów, kategorii i opisów księgowych.
- Automation: włączono ścisłe parsowanie CSV.
- Analytics: dodano lokalny agregator snapshotów CRM, projektów, produktów, księgi i podziału zysku, bez ujawniania danych kontaktowych.
- Testy: dodano regresje; pełny CI wymagany przed uznaniem pakietu za ukończony.

- Added end-to-end regression coverage for malformed JSON tool-call audit at the BaseAgent dispatch boundary.

- BaseAgent now records malformed JSON and non-object tool argument denials that occur before ToolExecutor dispatch, without retaining malformed payloads.

- Hardened automatic audit wiring for custom/test agents without a ToolExecutor; such agents remain compatible and are not given fabricated tool capabilities.

## 2026-12-20 — Shared audit wiring across agent entrypoints
- AgentEngine now connects its AuditLog to the model-callable ToolExecutor by default, covering CLI and standalone scheduler worker paths.
- Desktop engines explicitly defer injection to DesktopRuntimeController until the Security hash-chain gate succeeds.
- Added tests for default wiring, desktop deferral and option validation.

- Added privacy-preserving denial audit events for invalid arguments, unknown/disabled tools and non-model-callable execution attempts.

## 2026-12-20 — Complete model-tool access audit
- Expanded desktop audit coverage from workspace mutations to every registered model-callable tool, including reads and validation.
- Each validated operation records only tool name and risk class before execution; arguments and workspace/customer content are excluded.
- Audit persistence failure blocks the operation, preventing unrecorded reads, writes or validation.
- Added regression coverage for read/validation audit events and fail-closed behavior.

- Hardened Security shutdown: an audit persistence failure keeps audit injection active so a failed stop cannot silently leave workspace writes unaudited.

## 2026-12-20 — Desktop Security-to-tool audit integration
- Connected the verified desktop audit log to the interactive and scheduled agent tool executors after the Security startup integrity gate.
- Agent workspace writes now append a minimal intent event before mutation; paths and file contents are excluded, and audit-store failure blocks the write.
- The runtime detaches the audit dependency on Security shutdown; standalone tool executors remain unchanged unless explicitly injected.
- Added privacy, fail-closed, read-only compatibility and desktop lifecycle tests.

## 2026-12-20 — Event journal macOS CI follow-up
- Corrected the bounded-history persistence test to inspect a retained event rather than one intentionally evicted by the configured limit.
- Preserved the explicit closed-journal lifecycle error while retaining sanitized fail-closed handling for unexpected persistence failures.
- CI rerun pending; no passing result claimed.

## 2026-12-20 — Event journal CI correction
- Fixed recursive serialization of immutable nested event payloads for the SQLite journal.
- Wrapped all journal persistence failures in a stable fail-closed error so raw storage exception messages are not surfaced to callers.
- Corrected the test assertion to match the existing history-disabled validation message.
- GitHub Actions rerun required; no passing result is claimed yet.

## 2026-12-20 — Optional bounded SQLite event journal
- Added opt-in SQLite persistence for the bounded core event history; the default EventBus remains in-memory and creates no database.
- Events are committed before subscriber dispatch; storage errors fail closed and prevent handlers from running.
- Added restart recovery, event-name filtering, bounded retention, symlink-path rejection, POSIX owner-only permissions for newly created journals and explicit close lifecycle.
- Added regression, failure-mode, lifecycle and filesystem-permission tests.
- Clarified that this is a bounded history journal, not a durable queue or at-least-once delivery system.

## 2026-12-19 — Bounded core event bus and error contracts

## 2026-12-20 — Desktop control-plane integration and legacy request compatibility
- Wired the desktop-owned local storefront server through the read-only versioned control-plane wrapper.
- Added HTTP integration tests for desktop server lifecycle, storefront compatibility, loopback binding, occupied ports, optional IPv6, module inventory and read-only control-plane methods.
- Restricted the 16 KiB content-length guard to the versioned control-plane routes so legacy storefront routes retain their existing request-size behavior.
- Added a regression test for downstream handling of larger legacy requests.
- CI for exact commit `dc9a072f9aca2dc29cd6ffa4a7b9d242677925c7` is pending; no passing result is claimed.


- Added a synchronous in-process event bus with bounded subscribers/history/payloads, immutable JSON payloads, wildcard or exact-name subscriptions and per-handler failure isolation. It is not a durable queue.
- Added stable domain error codes and a sanitizer that never returns raw exception messages; task engine now stores only safe error codes.
- Hardened task engine input validation and repair-attempt limits.
- Aligned model-visible tool definitions with the exact registry used by the executor and stopped returning raw tool exception text to the model.
- Added unit tests and module documentation. Latest full cross-platform CI is still pending; earlier source snapshot passed 605 tests with 9 skips.

## 2026-12-19 — Read-only local control plane API

- Added loopback-only WSGI status, module catalog and local resource health endpoints under `/api/v1`; existing routes continue to pass through.
- Mutating methods are rejected, request path and content-length are bounded, responses use a stable JSON envelope and no-store/security headers.
- Health collection failures return a sanitized 503; AI flag reports `remote_requested`, not a claim that a provider is configured.
- Added API, method, malformed-input, health-failure, HEAD and loopback-bind tests. CI for this commit is pending.

# Changelog

## 2026-12-19 — Astra City foundations
- Added and documented the 14-domain module catalog.
- Expanded local memory with bounded short-term conversation memory and deterministic project-memory retrieval.
- Stabilized the scheduler heartbeat renewal test across macOS timing variations.
- Added read-only local control-plane endpoints for status, module inventory and resource health; mutations are rejected and the development API remains loopback-only.
- Added roadmap, configuration and troubleshooting documentation.
- No model API, Stripe Live, payments, production deployment, paid service, customer outreach, BOS or master merge was activated.

Earlier detailed history remains in Git commit history.


## 2026-12-20 — Optional project-memory TTL
- Added backwards-compatible `expires_at` migration for local SQLite project memory.
- Added opt-in TTL (1 second–10 years), expiration-aware project search and explicit expired-record cleanup. Existing records remain non-expiring unless callers set a TTL.
- Added migration, expiry, preservation and invalid-input tests. Updated memory, architecture, module catalog and project-state documentation.


## 2026-12-20 — Explicit module lifecycle runtime
- Added a process-local module runtime with explicit adapters, dependency-ordered startup, rollback, dependent-aware stop/disable and sanitized health snapshots.
- Added fail-closed behavior for uncertain stop outcomes and explicit recovery before retrying failed modules.
- Added regression tests for startup/stop failures, missing adapters, dependency order, rollback, enablement and recovery.
- Runtime does not discover plugins, launch workers, connect to networks or persist module state.

- Startup exceptions now trigger best-effort cleanup for partially acquired resources; cleanup failures remain failed and require explicit recovery.


## 2026-12-20 — Desktop runtime integration
- Connected the module lifecycle runtime to the real desktop Core event journal, Security audit-integrity gate and Automation scheduler worker.
- Added bounded worker lifecycle events and safe error metadata.
- Added read-only `/api/v1/runtime` diagnostics with explicit 503 behavior when no runtime is connected.
- Added fail-closed worker shutdown and dependency-preserving timeout behavior.
- Added desktop runtime, API, HTTP integration, eventing and failure-mode tests.


## 2026-12-20 — Task lifecycle event integration
- Connected interactive and scheduled AgentEngine task lifecycle events to the desktop Core EventBus.
- Added safe task event payloads and tests confirming that prompts and raw exception details are excluded.


## 2026-12-20 — Event journal backup and thread safety
- Stored the bounded desktop event history in the existing `astra.db`, keeping it within the current SQLite backup/restore boundary.
- Fixed SQLite journal connection thread affinity so the desktop worker and interactive task engine can publish through the same locked EventBus connection.
- Added backup, concurrent publishing and persistence/recovery regression coverage.


## 2026-12-20 — Desktop runtime diagnostics and operator controls
- Added a diagnostics view for actual module lifecycle and bounded event metadata, without rendering payloads.
- Added local UI controls to start/stop Core, Security and Automation; the HTTP control plane remains read-only.
- Reordered desktop shutdown to stop the local storefront before its runtime dependencies and keep the window open on uncertain shutdown.
- Added regression coverage for privacy, runtime availability and lifecycle restart.


- Hardened diagnostics refresh for initially empty Tk Treeviews and added a regression test.

- Corrected multiline formatting in desktop diagnostics and shutdown messages.

- Refresh runtime diagnostics after startup and cover safe desktop shutdown ordering/failure behavior.


## 2026-12-20 — Correct validation tool audit classification
- Explicitly labelled Python syntax and static HTML QA tools as `validation` rather than inheriting the registry's `read_only` default.
- Added regression coverage for both registry entries and documented that risk labels are descriptive audit metadata only.


## 2026-12-20 — Enforce agent tool permissions
- Enforced tool risk classes through a per-agent policy and one-operation workspace-write approval.
- Added a main-thread desktop approval prompt with bounded queue and timeout; background workers deny writes by default.
- Desktop policies require a verified audit sink; missing/stopped Security blocks workspace writes.
- Added tests and updated security/tooling documentation.


## 2026-12-20 — Default agent permission wiring
- AgentEngine now installs a deny-by-default tool policy for agents that do not provide an explicit policy, preventing silent workspace writes from CLI and worker paths.
- Explicit interactive desktop approval policies remain intact; added regression tests.

- Audit successful one-operation approvals before workspace writes and fail closed if the approval record cannot be persisted.
## 2026-12-20 — Trwała bramka wstrzymania wykonywania
- Dodano współdzieloną bramkę SQLite blokującą nowe zadania AgentEngine i uruchamianie zaplanowanych handlerów.
- Dodano komendy CLI /execution-stop i /execution-resume z dokładnym potwierdzeniem RESUME.
- Błędy odczytu/zapisu bramki blokują wykonanie; istniejące zadania nie są przerywane.
- Dodano testy trwałości, fail-closed i integracji z silnikiem oraz harmonogramem.

## 2026-12-20 — Sterowanie bramką wykonywania z desktopu
- Diagnostyka desktopowa pokazuje stan wspólnej bramki zadań.
- Dodano potwierdzane akcje wstrzymania i wznowienia (dokładne RESUME).
- Dodano test integracyjny współdzielonego stanu SQLite.

## 2026-12-20 — Role specjalistyczne i sekwencyjna orkiestracja
- Dodano role specjalistyczne aktywowane jawnie na istniejącym modelu, bez dodatkowych dostawców.
- Dodano sekwencyjną orkiestrację do trzech ról, preflight i raport lokalny.
- Dodano komendy CLI do listowania, włączania, wyłączania i uruchamiania ról.
- Dodano testy regresji dla offline, limitów, kolejności i awarii.

## 2026-12-20 — Wzmocnienie sandboxa
- Ograniczono odczyt i walidację markerów sandboxa oraz dane czasu.
- Dodano blokadę współbieżności dla managera sandboxów i utwardzono PATH/zmienne środowiskowe.
- Dodano testy regresji dla wyścigów, markerów, wartości niefinitywnych i walidacji typów.

## 2026-12-20 — Utwardzenie QA statycznych stron
- Odrzucono zewnętrzne zasoby i formularze; bezpieczne linki nawigacyjne HTTPS pozostają dozwolone.
- Inspekcja pliku jest ograniczona rozmiarem i typem, bez podążania za symlinkami na obsługiwanych systemach.
- Dodano testy regresji dla zasobów zewnętrznych, plików specjalnych i symlinków.


## 2026-12-20 — Punkt wznowienia Product Factory
- Zapisano zweryfikowany bazowy HEAD i zieloną macierz CI przed implementacją wieloplikowych artefaktów.
- Następny zakres obejmuje manifest SHA-256, limity, ochronę ZIP/path, lokalne zasoby i zgodność ze starym formatem.
- Implementacja wieloplikowa nie została jeszcze dodana; milestone bez zmian.


## 2026-12-20 — Wznowienie kolejki Astra City
- Skorygowano punkt wznowienia do HEAD `05a91c9` na `work/pc-first-no-model`; CI dla tego commita było jeszcze w toku.
- Wieloplikowa Product Factory pozostaje zaplanowana, niezaimplementowana; milestone bez zmian. Szczegóły blokady i dokładny następny krok zapisano w `PROJECT_STATE.md`.


## 2026-12-20 — Potwierdzenie CI punktu wznowienia Astra City
- Potwierdzono zielone CI dla HEAD `1d7008002e1ad334a33931c4e4c15726a0e28177`: Astra tests (Ubuntu/Windows Python 3.12 i 3.13 oraz cloud integration) i macOS Python 3.12/3.13.
- Zaktualizowano punkt wznowienia; implementacja wieloplikowej Product Factory nadal nie została rozpoczęta. Licznik milestone bez zmian.


## 2026-12-20 — Potwierdzenie końcowego CI wykonania 3
- Dla commita `7200a2ebcd70c6eeff72456495aa5587747c55cc` oba workflow zakończyły się sukcesem: Astra tests (`50684133625`) i macOS compatibility (`50684133649`).
- Wszystkie joby Ubuntu/Windows/macOS oraz cloud integration zakończone sukcesem; kompilacja, test suite, build/smoke pakietów i audyt zależności przeszły.
- Potwierdzenie dotyczy istniejącego kodu. Wieloplikowa Product Factory v2 nadal pozostaje następnym blokiem; milestone bez zmian.


## 2026-12-20 — Utwardzenie weryfikatora ZIP Product Factory
- Weryfikator paczek odrzuca teraz wpisy ZIP deklarujące w metadanych Unix dowiązanie symboliczne lub pliki specjalne.
- Dopuszczone metody kompresji ograniczono do STORE i DEFLATE; nieobsługiwane metody są odrzucane kontrolowanym błędem.
- Dodano regresje dla wpisu symlink oraz ZIP-LZMA.
- Weryfikacja CI dla nowego commita pozostaje wymagana. Zmiana wzmacnia paczki v1, ale nie realizuje wieloplikowej Product Factory v2.


- CI dla commita f287be5 wykryło wyłącznie niedopasowanie tekstu regexu w nowym teście ZIP-LZMA (kod odrzucenia działał prawidłowo). Poprawiono oczekiwany komunikat; pełna macierz CI dla poprawki wymagana.


## 2026-12-20 — Bounded Product Factory QA transitions
- Replaced unbounded artifact reads during `ready` and approved `delivered` transitions with bounded regular-file descriptor reads.
- QA transitions now hash the bounded in-memory bytes and compare them before/after static inspection, failing closed if the artifact changes during validation.
- Added an integration regression proving both transitions use the bounded reader.
