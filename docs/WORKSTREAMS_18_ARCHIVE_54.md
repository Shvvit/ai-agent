# Astra AI — 18 równoległych strumieni realizacji

Każdy strumień ma trzy obowiązkowe podetapy: (1) audyt kodu/testów/granic, (2) implementacja i regresje, (3) integracja, dokumentacja i odbiór CI. To jest plan wykonawczy, nie deklaracja ukończenia.

**Zasada:** niezależne audyty są prowadzone równolegle; zmiany są integrowane w małych, spójnych commitach na `work/pc-first-no-model`. Nie uruchamiamy 18 niezależnych procesów/agentów, jeśli środowisko ich nie udostępnia.

**Stan cyklu:** 18/18 strumieni ma wstępne mapowanie kodu i testów. Pierwotny tracker: 46 ukończonych, 8 częściowych, 0 otwartych (92,6% ważonego postępu). Częściowe pozycje zawierają jawnie opisane blokady techniczne lub odbiór właścicielski; nie oznacza to gotowości produkcyjnej.

## 01. Tożsamość, logowanie i sesje

Zakres: `api/cloud.py · tests/test_cloud.py · tests/test_stage2_integration.py`

1. [x] Wstępny audyt źródeł, testów i granic modułu.
2. [x] Login KDF ograniczony do 12–256 znaków; dummy PBKDF2 dla nieznanych kont (pełne CI PASS na SHA 21445fa).
3. [x] Test login/logout z rotacją sesji i CSRF oraz PostgreSQL E2E wygaśnięcia, hashowania i odwołania sesji. Pełne Astra tests/Cloud PostgreSQL/Linux/Windows/macOS PASS na kodowym SHA 5cdac02.

## 02. Granice API, origin i walidacja wejścia

Zakres: `api/app.py · api/order_intake.py · tests/test_api.py · tests/test_order_intake.py`

1. [x] Wstępny audyt źródeł, testów i granic modułu.
2. [x] Ujednolicono DNS w origin Cloud i SecurityPolicy oraz walidację portów/hostów; pełne CI PASS na SHA c726ecd.
3. [x] Fail-closed odrzucanie zduplikowanych kluczy JSON na każdym poziomie obiektu oraz regresje origin/host, limitu body i CSRF. Pełne Astra tests i macOS CI PASS na kodowym SHA 5cdac02.

## 03. Cloud: tenant isolation i lifecycle zamówień

Zakres: `api/cloud.py · tests/test_cloud_postgres.py · docs/CLOUD_HOSTING.md`

1. [x] Wstępny audyt źródeł, testów i granic modułu.
2. [x] Dodano API wątków wiadomości GET/POST dla zamówienia; sprawdzanie właściciela/tenanta, admin access, CSRF, rate limit, limit 4000 znaków i 100 wiadomości na odczyt. Regresje tras lokalnie PASS; PostgreSQL E2E oczekuje na CI.
3. [~] PostgreSQL regresje cross-tenant dla PayPal capture i wiadomości oraz test sesji/CSRF/404 przechodzą w Cloud/PostgreSQL CI na SHA 5cdac02. Desktop UI i powiadomienia wiadomości nadal nie istnieją.

## 04. Płatności: PayPal, Stripe i ledger

Zakres: `api/paypal_gateway.py · api/stripe_gateway.py · tests/test_cloud_postgres.py`

1. [x] Wstępny audyt źródeł, testów i granic modułu.
2. [x] Idempotencja capture/PaymentIntent; publiczne URL powrotu PayPal/Stripe i linki providerów walidowane wspólnym helperem; testy CI PASS na SHA afe7a9e.
3. [x] Idempotencja capture/PaymentIntent, walidacja publicznych URL i regresje PostgreSQL przechodzą pełne Astra tests/Cloud/PostgreSQL/Linux/Windows/macOS CI na SHA 5cdac02. Live payments pozostają celowo nieaktywne i nie są wymagane do zaliczenia testów.

## 05. Rate limiting i ochrona przed nadużyciami

Zakres: `security/rate_limiter.py · api/order_intake.py · tests/test_security.py`

1. [x] Wstępny audyt źródeł, testów i granic modułu.
2. [x] Dodano współdzielone fixed-window limity PostgreSQL dla auth IP, konta i publicznych leadów; identyfikatory są hashowane, liczniki atomowe i fail-closed, a lokalny limiter sliding-window nadal ogranicza pamięć i ruch.
3. [x] PostgreSQL regresja dwóch instancji CloudStore, brak surowego identyfikatora i reset fixed-window po upływie okna przechodzą Cloud/PostgreSQL CI na SHA 5cdac02. Lokalny key-cap 4096 pozostaje warstwą dodatkową.

## 06. Sekrety, konfiguracja i redakcja logów

Zakres: `security/secrets.py · security/credentials.py · tests/test_secrets.py`

1. [x] Wstępny audyt źródeł, testów i granic modułu.
2. [x] Utwardzono AI_BASE_URL oraz odczyt sekretów PayPal/Stripe/webhooków przez EnvironmentSecretProvider; odrzucono nieprawidłowe znaki sterujące, dodano redakcję sekretów z obsługą nakładających się wartości i regresje lokalnie PASS.
3. [~] Regresje złych wartości, nakładających się sekretów i deterministycznej redakcji przechodzą lokalnie oraz w pełnym CI na kodowym SHA `5cdac02`. Pozostaje osobny odbiór logów w rzeczywistej konfiguracji hostingu; nie jest to zastępowane przez CI.

## 07. Filesystem, workspace i path traversal

Zakres: `security/path_guard.py · business/quality.py · tests/test_path_guard.py`

1. [x] Wstępny audyt źródeł, testów i granic modułu.
2. [x] Walidator URL statycznego HTML odrzuca błędne etykiety DNS; pełne CI PASS na SHA c726ecd.
3. [~] Istnieją testy symlinków, junctions (Windows-only), traversal i ścieżek POSIX/Windows. Nie deklarujemy ochrony przed TOCTOU dla samego resolve-path; operacje z niezaufanymi współbieżnymi writerami wymagają bezpiecznego openat/handle-based API. Pełny lokalny zestaw PASS.

## 08. Backup, restore i rollback

Zakres: `storage/backup.py · tests/test_backup.py · docs/INSTALLATION.md`

1. [x] Wstępny audyt źródeł, testów i granic modułu.
2. [x] Audyt potwierdził integrity_check, odmowę restore przy SQLite sidecarach, staging i atomową podmianę bazy oraz walidację ZIP.
3. [~] Lokalny drill czystego odtworzenia SQLite i workspace ZIP PASS; pomiar RPO/RTO i odbiór na PC właściciela nadal wymagane.

## 09. SQLite stores, migracje i integralność

Zakres: `storage/database.py · storage/migrations.py · tests/test_store_symlink_rejection.py`

1. [x] Wstępny audyt źródeł, testów i granic modułu.
2. [x] Bezpośrednie symlinki odrzucane w 18 wejściach SQLite; regresje i pełne CI PASS na SHA c726ecd.
3. [x] Migracje AgentRunStore (fencing token) i PersistentScheduler oraz współbieżna alokacja Treasury przechodzą pełne CI na SHA 5cdac02. Puste legacy moduły storage/database.py i storage/migrations.py nie są używane przez aktywne ścieżki.

## 10. Orkiestracja agentów i limity

Zakres: `agents/orchestrator.py · agents/manager.py · tests/test_agent_orchestration.py`

1. [x] Wstępny audyt źródeł, testów i granic modułu.
2. [x] Audyt potwierdził limit trzech ról, preflight wszystkich agentów, bounded task/result/output, heartbeat i fencing token trwałego runu.
3. [~] Dodano test równoległego wykonania, odrzucenia agenta ogólnego i potwierdzenie, że po błędzie orchestrator czeka na zakończenie rodzeństwa oraz zwalnia blokadę. Timeouty i bezpieczne anulowanie aktywnego wątku Pythona nadal wymagają zmiany modelu wykonania (np. izolowany subprocess); budżety per rola pozostają otwarte.

## 11. Trwały stan agentów i wznowienia

Zakres: `agents/run_store.py · tests/test_agent_run_store.py`

1. [x] Wstępny audyt źródeł, testów i granic modułu.
2. [x] Dodano per-run fencing token; heartbeat/checkpoint/finish/fail wymagają aktualnego tokenu, a resume go rotuje.
3. [x] Regresja stale-worker i migracji istniejącej bazy SQLite PASS w pełnym CI na SHA afe7a9e.

## 12. Sandbox, narzędzia i execution gate

Zakres: `security/execution_gate.py · security/permissions.py · tests/test_execution_gate.py`

1. [x] Wstępny audyt źródeł, testów i granic modułu.
2. [x] SecurityPolicy odrzuca whitespace/control/DEL/backslash w URL i wymaga HTTPS + jawnej allowlist; regresje PASS na SHA afe7a9e.
3. [~] Testy adversarial obejmują traversal, symlinki, brak dziedziczenia sekretów, allowlist capabilities, bounded output i wymaganie approval. Nadal brak twardej izolacji procesu/namespace/sieci i limitów OS; bez wdrożenia OS sandbox nie uznajemy tej granicy za produkcyjnie zamkniętą.

## 13. CRM, pipeline i proces klienta

Zakres: `business/pipeline.py · business/projects.py · tests/test_customer_workflow.py`

1. [x] Wstępny audyt źródeł, testów i granic modułu.
2. [~] Walidacja CTA legacy pipeline ograniczona do publicznych hostów HTTPS; równolegle audyt przejścia lead → brief → oferta → produkt.
3. [x] E2E lead → brief → oferta → produkt → ZIP → odbiór na danych testowych przechodzi pełne Astra tests/Cloud CI na SHA 5cdac02. Test nie wysyła ofert ani nie inicjuje płatności.

## 14. Product Factory: generator i QA

Zakres: `business/static_application.py · business/quality.py · tests/test_static_application.py`

1. [x] Wstępny audyt źródeł, testów i granic modułu.
2. [x] CTA v2 i legacy generator odrzucają lokalne/private hosty i malformed DNS; regresje i pełne CI PASS na SHA afe7a9e.
3. [x] Testy renderer escaping, statycznego QA, semantyki/dostępności, aktywnego HTML, URL, CSS, duplicate IDs i limitu 2 MiB przechodzą pełne CI na SHA 5cdac02.

## 15. Delivery ZIP, manifest i assets

Zakres: `business/delivery_manifest.py · business/delivery_zip.py · tests/test_delivery_package.py`

1. [x] Wstępny audyt źródeł, testów i granic modułu.
2. [x] Audyt potwierdził deterministyczny manifest SHA-256, limity, kolizje Unicode/casefold i walidację ścieżek POSIX/Windows.
3. [x] Testy ZIP adversarial i testy pakietu przechodzą pełne Astra tests oraz build/smoke CI na SHA 5cdac02.

## 16. Analityka, historia KPI i treasury

Zakres: `business/analytics.py · business/analytics_history.py · business/treasury.py · tests/test_analytics_history.py · tests/test_treasury.py`

1. [x] Wstępny audyt źródeł, testów i granic modułu.
2. [x] Odrzucanie symlinków w bazach Analytics/Treasury oraz pozostałych magazynach; agregaty bez PII.
3. [x] Retencja Analytics, agregaty bez PII, spójność ledger, niezmienność alokacji i konkurencyjne alokacje z wielu instancji przechodzą pełne CI na SHA 5cdac02.

## 17. Scheduler, worker i event bus

Zakres: `automation/scheduler.py · automation/worker.py · tests/test_scheduler_worker.py`

1. [x] Wstępny audyt źródeł, testów i granic modułu.
2. [x] Odrzucanie symlinków bazy schedulera; audyt lease/retry/dead-letter.
3. [x] Testy awarii handlera, retry/backoff, wygaśnięcia lease, restartu, dead-letter i odporności event bus przechodzą pełne CI na SHA 5cdac02.

## 18. CI, release, dokumentacja i gotowość

Zakres: `.github/workflows/* · docs/LAUNCH_READINESS.md · docs/ROADMAP.md`

1. [x] Wstępny audyt źródeł, testów i granic modułu.
2. [x] Audyt czterech workflow: matrix Linux/Windows/macOS, Cloud PostgreSQL, package smoke, dependency audit i Windows installer. Zabezpieczono release.yml: tag push tylko weryfikuje; publikacja GitHub Release wymaga ręcznego workflow_dispatch i jawnego confirm_publish=true. PR #4 pozostaje otwarty i niescalony.
3. [~] Astra tests, Cloud/PostgreSQL, Windows installer oraz macOS Python 3.12/3.13 mają PASS na dokładnym kodowym SHA `5cdac0260a8e3a48e0a6f9e58a0dd8075ffda052` (runy `52369392324`, `52369392311`, `52369392341`). Pozostają ręczny odbiór PC właściciela, próby rollback/restore i świadoma decyzja o release/deploy; żadna z tych czynności nie jest symulowana przez CI.

## Kryteria zakończenia cyklu

- [x] Wszystkie 54 podetapy mają status zakończony albo jawnie opisany status częściowy z konkretną blokadą; brak pozycji bez klasyfikacji.
- [ ] Pełne Astra tests, macOS compatibility i Windows installer przechodzą na tym samym końcowym SHA.
- [ ] Testy PostgreSQL/cloud, regresje bezpieczeństwa i audyt zależności przechodzą.
- [ ] Dokumentacja stanu, changelog, roadmapa i launch readiness są zgodne z kodem.
- [ ] Ręczne testy na komputerze właściciela i zewnętrzne bramki są odrębnie oznaczone; zielone CI nie zastępuje odbioru.
- [ ] PR #4 pozostaje niescalony do osobnej zgody; `master` pozostaje nietknięty.


### Additional cross-workstream security pass — payment redirect targets

- [x] Introduced a shared fail-closed URL policy for payment-provider return destinations.
- [x] Integrated it into both PayPal and Stripe checkout creation.
- [x] Added direct policy tests and provider-level tests proving rejected URLs never reach network openers.
- [ ] Await full CI for the resulting commit.


### Workstream 12 — Browser/sandbox network boundary follow-up

- [x] Prevent explicit allowlists from re-enabling local/special-use DNS destinations.
- [x] Add policy-construction and navigation regression tests.
- [ ] Verify final commit across platform CI.


### Workstream 04 — Provider API redirect boundary

- [x] Disable automatic Stripe API redirects.
- [x] Enforce exact provider API response host and default HTTPS port for Stripe and PayPal.
- [x] Add hostile final-URL regression tests.
- [ ] Verify on the final CI SHA.


### Workstream 05 — Rate limiter key-flood resource bound

- [x] Throttle global cleanup when the bounded key table is full.
- [x] Keep admission fail-closed while cleanup is deferred.
- [x] Add deterministic tests for purge frequency and expiry recovery.
- [ ] Verify on the final CI SHA and review multi-instance limitations.


### Workstream 03/17 — Cloud worker lease fencing

- [x] Unique per-claim lease token, reusing the existing lease_owner field.
- [x] Worker carries the claim token to completion/failure; stale executions cannot reuse a stable worker ID.
- [x] Added a PostgreSQL same-worker reclaim regression.
- [ ] Await PostgreSQL integration and full platform CI.


### Workstream 12 — URL parser boundary

- [x] Reject parser-differential characters before URL parsing.
- [x] Add regression tests for backslash, whitespace and DEL.
- [ ] Await cross-platform CI.


### Workstream 11 — Durable orchestration fencing

- [x] Persist a fresh opaque lease token for each run.
- [x] Require the token for heartbeat, step checkpoints, completion and failure.
- [x] Rotate the token on resume and reject stale worker writes.
- [ ] Verify migration and cross-platform CI.


### Verified CI checkpoint — 2026-12-27

- [x] Astra tests: Linux/Windows Python 3.12/3.13, Cloud/PostgreSQL integration and demo package verification PASS on `afe7a9e303c7ea418bf5a1f43fe82d5d9f37b5a3`.
- [x] macOS compatibility Python 3.12/3.13 PASS on the same SHA.
- [x] Windows installer build and smoke-test workflow PASS on the same SHA.
- [ ] Manual owner-PC acceptance, backup/restore/rollback drill, independent security review and legal/privacy readiness remain external gates.



## 2026-12-28 — Wykonanie bloku A

- Commit kodu: `c57edc51e5bbd18184ec8f465f27faab6aee9142`.
- Strumień 06: walidowany odczyt sekretów PayPal/Stripe i webhooków; redakcja wartości nakładających się; regresje nieprawidłowych znaków sterujących.
- Strumień 08: lokalny drill SQLite backup/restore i workspace ZIP PASS; backup 8 192 B, czas backupu 0,002453 s, restore 0,003590 s w tym środowisku. To pomiar lokalny, nie gwarancja produkcyjnego RPO/RTO.
- Strumienie 10/15/17: testy istniejącej orkiestracji, ZIP adversarial oraz scheduler/worker/event bus uruchomione; nie dodano nowego zakresu funkcji w tych strumieniach.
- Pełny lokalny zestaw: 1 354 passed, 20 skipped. Zakresowy zestaw 246 passed, 19 skipped. PostgreSQL/cloud testy pominięte lokalnie, ponieważ brak DATABASE_URL.
- Astra tests, macOS compatibility i Windows installer dla SHA powyżej zostały uruchomione; ostatni odczyt: w toku/pending. Żaden z tych workflow nie jest jeszcze zaliczony w tym raporcie.
- Żadne podetapy nie są uznane za końcowo odebrane bez CI; strumienie 03, 10, 12 i pozostałe otwarte wymagają dalszej implementacji oraz testów.



### Workstream 03 — cross-tenant payment lookup regression

- [x] Add a PostgreSQL test proving a second customer cannot retrieve another tenant's PayPal capture request or order list entry.
- [ ] Execute the regression in the Cloud/PostgreSQL CI job; local environment has no DATABASE_URL.
- [x] Implement customer/admin message endpoints with parent-order authorization, CSRF, per-user rate limit and bounded message content.
- [ ] Execute PostgreSQL cross-tenant message tests in Cloud CI; desktop UI and notifications remain out of scope.



### Workstream 10 — parallel specialist validation

- [x] Verify the three-role cap, preflight checks, tool-free specialist requirement, bounded task/result sizes and durable lease heartbeat.
- [x] Add a barrier-based test proving two independent specialists execute concurrently and preserve result order.
- [x] Add a regression rejecting the general agent from specialist parallel mode.
- [ ] Add cooperative cancellation/timeouts and per-role budget enforcement; running Python threads cannot be safely force-killed.



### Workstream 05 — shared Cloud rate limiting

- [x] Add an atomic PostgreSQL fixed-window counter shared by CloudStore instances.
- [x] Hash account/IP subjects before persistence; fail closed on database errors; retain local bounded sliding-window admission as defense in depth.
- [x] Add bounded cleanup of up to 50 inactive database keys per admission.
- [ ] Execute the two-instance PostgreSQL regression in Cloud CI; local DATABASE_URL is unavailable.



## 2026-12-28 — Domykanie 18 strumieni, blok testowy

- Kod: commit `608e2e02bb8d11fa34dc3b6ebecc379cb2fcaa4d`; następny commit `d39f6ec776707b35ac1c216834619c29686499ea` zmienia wyłącznie workflow publikacji release.
- Cloud API odrzuca zduplikowane klucze JSON również w obiektach zagnieżdżonych; dodano test login/logout potwierdzający rotację tokenów sesji/CSRF i unieważnienie tylko wylogowanej sesji.
- Treasury: dodano test konkurencyjnych prób alokacji z dwóch niezależnych instancji oraz property-style zestaw kontrolujący zachowanie wszystkich groszy przy nierównych podziałach.
- Pełny lokalny zestaw na źródłach odpowiadających kodowemu SHA, z nowymi zmianami nałożonymi 1:1: 1 367 passed, 23 skipped, 0 failed. `compileall`, katalog modułów i `node --check` dla panelu i storefront PASS.
- CI dla kodowego SHA 608e2e02: Linux Python 3.12/3.13 PASS, Cloud/PostgreSQL PASS; Windows matrix jeszcze in progress, macOS queued/pending w ostatnim odczycie.
- Workflow release wymaga teraz ręcznego `workflow_dispatch` i jawnego `confirm_publish=true`; tag push nie publikuje automatycznie. Nie uruchomiono publikacji.
- Ograniczenia: brak DATABASE_URL lokalnie, brak owner-PC acceptance/RPO-RTO, brak OS-level sandbox i bezpiecznego przerwania już działającego wątku Pythona. Nie są one oznaczone jako ukończone.



## 2026-12-28 — Końcowy blok testów

- Kodowy SHA: `5536a7a31226fa59f48225a6ea7de407b9fbaafd`.
- Dodatkowe regresje: PostgreSQL session expiry/revocation i fixed-window rollover; orchestrator równoległy czeka na pozostałe role po błędzie i pozostaje ponownie używalny.
- Pełny lokalny zestaw na archiwum źródłowym z dokładnymi zmianami kodu/testów: 1 368 passed, 25 skipped, 0 failed. `compileall`, module catalog i JavaScript syntax PASS. PostgreSQL cases skipped lokalnie z powodu braku DATABASE_URL.
- CI dla SHA 5536a7a3: w ostatnim odczycie Windows Installer in progress; macOS i macierz Astra oczekują. Nie deklarować finalnego cross-platform PASS przed ukończeniem.
- Pozostałe twarde blokady: OS-level sandbox/izolacja sieci i zasobów, bezpieczna anulacja aktywnego wątku, odbiór na PC właściciela, rzeczywiste RPO/RTO, legal/privacy owner input oraz release/deploy approval.


### Workstream 03/18 — PostgreSQL CI assertion correction (2026-12-28)

- [x] Diagnose the Cloud/PostgreSQL CI failure from job logs: psycopg returns a native `uuid.UUID`, while the registration helper exposes the same identifier as text.
- [x] Normalize the session identity assertion to compare string representations; production session code is unchanged.
- [~] Re-run Astra tests, Cloud/PostgreSQL, macOS compatibility and Windows installer against one exact final SHA.
- [ ] Keep owner-PC acceptance, real restore/RPO/RTO, OS sandbox isolation and legal/privacy inputs as external launch gates.


### Workstream 04/18 — Owner acceptance and recovery rehearsal preparation (2026-12-28)

- [x] Add an owner-facing PC acceptance checklist with reproducible commands and evidence requirements.
- [x] Document safe local SQLite backup/restore rehearsal and measured RPO/RTO.
- [x] Document PostgreSQL backup/restore rehearsal restricted to a separate non-production database with explicit destructive confirmation.
- [x] Record OS sandbox support boundary and legal/privacy operator inputs.
- [~] Owner must execute and sign off the PC and recovery drills; these cannot be simulated by repository CI.
- [~] CI for documentation HEAD `64ac66c1` is pending; Cloud/PostgreSQL and Ubuntu checks passed on parent code SHA `6c6b98fc`, Windows/macOS were not yet complete.


## 2026-12-28 — Audyt końcowy i aktualizacja punktu kontrolnego

- Dokładny checkpoint kodu: `d8b005927d9ccddfde95a0e4548135baaddec772`.
- Lokalny pełny zestaw: 1 368 passed, 25 skipped, 0 failed; compileall, katalog modułów, JS syntax i shell syntax PASS.
- Astra tests run `52317281720` PASS; Windows installer run `52317281671` PASS; macOS 3.13 PASS, macOS 3.12 job `161959415107` pozostaje QUEUED. Nie uznawać całego workflow macOS za zaliczony.
- Ważony tracker bez zmiany: 36 done + 17 partial + 1 open = 82,4%. Brak podstaw do podniesienia wyniku tylko na podstawie ponownego uruchomienia testów.
- Pełny raport: `docs/FINAL_AUDIT_2026-12-28.md`.
- Bramki: owner-PC acceptance, rzeczywiste backup/restore i RPO/RTO, twardy OS sandbox, subprocess cancellation, TOCTOU-safe filesystem operations, legal/privacy owner input. Status danych klientów: NOT READY.


### Workstream 10/18 — Remote provider response deadline (2026-12-28)
- [x] Add a monotonic deadline for streamed model response-body chunks.
- [x] Bound HTTP I/O inactivity and connect waits; preserve conservative budget settlement on unknown provider outcome.
- [x] Add regression coverage and isolate the fake monotonic clock.
- [~] Full CI on exact final SHA `6dfc8f4` is pending/queued; prior SHA had Ubuntu and Cloud/PostgreSQL PASS, Windows still in progress.
- [ ] Hard cancellation of active model calls and OS-isolated worker execution remain separate work; this deadline is not a force-kill mechanism.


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


## 2026-12-28 — Ponowna kalkulacja pierwotnego trackera po pełnym CI
- Podstawa: dokładnie 54 podetapy w 18 głównych strumieniach; liczymy wyłącznie ich trzy numerowane pozycje, nie dodatkowe checklisty i notatki poniżej.
- Astra tests `52369392324`, Windows installer `52369392311` i macOS compatibility `52369392341` zakończone `completed/success` dla kodowego SHA `5cdac0260a8e3a48e0a6f9e58a0dd8075ffda052`. macOS Python 3.12 i 3.13 oba PASS.
- Po potwierdzeniu Cloud/PostgreSQL, regresji JSON/origin, migracji, Product Factory, ZIP, Analytics/Treasury i schedulera zamknięto 10 wcześniej częściowych podetapów w strumieniach 01, 02, 04, 05, 09, 13, 14, 15, 16 i 17.
- Nowy licznik: 46 ukończonych, 7 częściowych, 1 otwarty. Ważony wskaźnik `(46 + 0.5 × 7) / 54 = 91.67%`, raportowany jako **91,7%**.
- Pozostałe częściowe: strumień 03 (brak desktop UI/powiadomień), 06 (odbiór logów na realnym hostingu), 07 (TOCTOU dla ogólnego FileManager), 08 (właścicielski restore/RPO/RTO), 10 (twarda anulacja i budżety per rola), 12 (izolacja OS dla niezaufanego kodu), oraz 18 (odbiór/rollback i decyzje właściciela). Strumień 18 pozostaje otwarty, ponieważ wymaga także odbioru na docelowym PC i autoryzacji release.
- Wynik 91,7% jest postępem technicznym pierwotnego trackera, a nie gotowością produkcyjną ani zgodą na dane klientów. Zewnętrzne bramki nie są symulowane.
