# Astra Cloud — hosting i wdrożenie

## Architektura
- `api/cloud_server.py` serwuje na jednym originie stronę `web/cloud-index.html`, konfigurator `apps/web/`, panel `/panel/` i chmurowe API. Istniejący Render Static Site nadal publikuje `web/index.html` bez linków do tras backendu.
- `api/cloud.py` zapewnia PostgreSQL-only storage, rejestrację, logowanie, sesje, CSRF, tenant isolation i zamówienia.
- `api/server.py` pozostaje lokalnym serwerem developerskim/desktopowym i nadal blokuje publiczne bindy.
- `api/cloud_client.py` udostępnia klienta HTTPS dla aplikacji PC.
- `api/cloud_worker.py` obsługuje trwałą kolejkę PostgreSQL dla zadań `order_intake_review`. Każde nowe zamówienie tworzy zadanie w tej samej transakcji co rekord zamówienia. Worker pobiera zadania z blokadą `FOR UPDATE SKIP LOCKED`, używa dzierżaw, odzyskuje wygasłe zadania, ponawia błędy z backoffem i kończy po pięciu próbach. Obecny handler tworzy wyłącznie deterministyczny brief intake; nie generuje jeszcze produktów, nie wykonuje kodu klienta, nie wywołuje AI ani nie kontaktuje się z klientem.

## Bezpieczeństwo
- Hasła: PBKDF2-HMAC-SHA256 z unikalną solą; sesje: losowe tokeny, w bazie przechowywany tylko SHA-256; cookie HttpOnly/SameSite=Lax/Secure.
- Żądania modyfikujące wymagają tokena CSRF. Origin przeglądarki jest ograniczony do `ASTRA_ALLOWED_ORIGIN`; CORS dopuszcza wyłącznie ten origin i credentials.
- Logowanie/rejestracja mają niezależne limity 30 prób/15 min na IP i 10 prób/15 min na konto. Publiczne leady mają limit 10 prób/15 min na IP. CloudStore zapisuje hashowane identyfikatory w PostgreSQL, dzięki czemu fixed-window budżet jest wspólny dla instancji; lokalny sliding-window i key cap pozostają dodatkową ochroną.
- Publiczna rejestracja tworzy wyłącznie rolę customer, wymaga zgody użytkownika i jest domyślnie wyłączona przez `ASTRA_PUBLIC_REGISTRATION_ENABLED=false`. Włącz ją dopiero po publikacji zatwierdzonej polityki prywatności i retencji. Administrator jest provisionowany z `ASTRA_ADMIN_EMAIL` i `ASTRA_ADMIN_PASSWORD` (minimum 16 znaków).
- Klienci widzą tylko własne zamówienia. Admin może przeglądać wszystkie i zmieniać statusy.
- Brak płatności, wysyłki e-mail, publicznego uploadu, inference, zdalnego wykonywania kodu i automatycznych publikacji. Worker przetwarza tylko ściśle określony typ zadania, a nie dowolny kod lub payload klienta.
- Załączniki są wyłącznie lokalnym podglądem przeglądarki; nie są wysyłane do serwera.

## Darmowy hosting i ograniczenia

Blueprint `render.yaml` deklaruje jeden darmowy Render Web Service. Serwis obsługuje jednocześnie stronę, konfigurator, panel i API. Darmowy Render Web Service zasypia po 15 minutach bez ruchu przychodzącego, po czym pierwsze żądanie wybudza go (zwykle około minuty). System plików jest ulotny — dane klientów nie mogą być przechowywane lokalnie.

### Worker w darmowym serwisie

Darmowy wariant używa worker-a uruchamianego na żądanie, bez osobnego procesu i bez ciągłego odpytywania bazy. Po utworzeniu zamówienia API natychmiast próbuje przetworzyć zadanie tego zamówienia; gdy klient lub administrator otwiera listę zamówień, API może przetworzyć jedno oczekujące zadanie z kolejki. Dzięki temu baza Neon może skalować compute do zera, gdy nikt nie korzysta z aplikacji.

Worker przetwarza wyłącznie zadania `order_intake_review`: waliduje brief i oznacza zamówienie jako przejrzane. Nie wywołuje modelu, nie generuje jeszcze strony/aplikacji, nie uruchamia kodu klienta, nie kontaktuje się z klientem i nie pobiera płatności. Błędy są zapisywane z backoffem; na darmowym hostingu ponowienie następuje przy kolejnym żądaniu użytkownika. Osobny proces `astra-cloud-worker` pozostaje dostępny dla hostingu z ciągłym workerem, gdy będzie na to budżet.

To rozwiązanie nie jest hostingiem 24/7 i nie wykonuje zadań, gdy nikt nie korzysta z serwisu. Nie stosujemy sztucznego pingowania w celu omijania limitów darmowego planu.

### Baza danych — zalecany wariant bez karty

Nie używamy darmowego Render Postgres jako trwałej bazy: Render Free Postgres wygasa po 30 dniach i nie zapewnia backupów. Zalecany jest Neon Free jako zewnętrzny PostgreSQL:
- $0/miesiąc, bez wymagania karty według informacji Neona;
- 1 GB Postgres storage na projekt, 100 CU-hours na projekt/miesiąc i 5 GB transferu na projekt/miesiąc;
- compute skaluje się do zera po 5 minutach bezczynności i budzi się przy następnym zapytaniu;
- darmowy plan nie zapewnia harmonogramu automatycznych backupów; dostępny jest jeden ręczny snapshot i ograniczona historia przywracania.

Limity i warunki mogą się zmienić. Neon Free jest odpowiedni na wczesny prototyp i pierwsze testy, ale nie należy traktować go jako gwarantowanej, bezawaryjnej bazy produkcyjnej. Przed przyjęciem rzeczywistych danych klientów trzeba skonfigurować i przetestować niezależny backup/odtwarzanie.

Zdalny PostgreSQL musi używać TLS (`sslmode=require` lub mocniejsze); wyjątek bez TLS dotyczy wyłącznie localhost w testach. Usługa nie startuje bez `DATABASE_URL`, `ASTRA_ALLOWED_ORIGIN` (dokładny HTTPS origin bez ścieżki), `ASTRA_ADMIN_EMAIL` i `ASTRA_ADMIN_PASSWORD`. Sekretów nie umieszczaj w repozytorium.

### Konfiguracja wdrożenia (wymaga działań właściciela kont)

1. Utwórz projekt PostgreSQL w [Neon](https://neon.com/) na planie Free i skopiuj connection string PostgreSQL z TLS. Nie wklejaj go do czatu ani repozytorium.
2. W Render utwórz nowy Blueprint/Web Service z repozytorium `Shvvit/ai-agent`, gałąź `work/pc-first-no-model`, plik `render.yaml`. Nie zmieniaj ani nie usuwaj istniejącego Static Site.
3. W zmiennych środowiskowych nowego Web Service ustaw `DATABASE_URL` na connection string Neon, `ASTRA_ADMIN_EMAIL` na adres administratora, `ASTRA_ADMIN_PASSWORD` na unikalne hasło administratora (minimum 16 znaków) i `ASTRA_ALLOWED_ORIGIN` na dokładny HTTPS adres nowego serwisu Render.
4. Pozostaw `ASTRA_PUBLIC_REGISTRATION_ENABLED=false`, dopóki nie zostanie przygotowana i sprawdzona polityka prywatności z prawdziwymi danymi administratora danych, kontaktem, celami i okresem retencji.
5. Po deployu sprawdź `/healthz`, logowanie administratora, widok panelu, izolację kont i testowe zamówienie. Testowe dane usuń po weryfikacji.

Deploy nie został wykonany, nie skonfigurowano sekretów, bazy ani konta Neon. Nie przeprowadzono żadnych płatności.

## Ograniczenia przed uruchomieniem
- Obecny formularz wymaga zalogowania w `/panel/` i adresu e-mail zgodnego z kontem. Po zalogowaniu wraca do konfiguratora.
- Aplikacja desktopowa ma zakładkę Astra Cloud: logowanie, pobieranie listy zamówień i wylogowanie; hasło nie jest zapisywane, sesja istnieje tylko w pamięci. Desktop nie wykonuje zadań agenta w chmurze, prywatnego object storage, wiadomości, maili, płatności, resetowania haseł ani weryfikacji e-mail.
- Brak polityki prywatności/retencji, danych firmy, procedury usuwania danych, backupów i monitoringu produkcyjnego.
- Agent cloud ma już kolejkę i worker do automatycznego przyjęcia oraz wstępnej analizy zamówień. Nadal nie ma chmurowego generatora produktów ani automatycznego QA/dostawy. Model pozostaje wyłączony, dopóki użytkownik nie skonfiguruje API i limitów.
- Darmowy hosting jest demonstracyjny, nie gwarantuje 24/7 ani trwałości danych. Produkcyjny hosting wymaga świadomej decyzji o kosztach i dostawcy bazy.


## Existing Static Site compatibility
The existing Render Static Site continues to publish `web/index.html` and is kept free of links to backend-only routes. The new cloud Web Service serves `web/cloud-index.html` at its root, plus `/panel/`, `/zamowienie/` and the API. This prevents a push from breaking the currently hosted static site before the new Web Service is deployed and explicitly selected for cutover.


## Potwierdzone testy implementacji
Commit kodu: `2af3f40f52015122e89d5455b26de6e390f3f7f9`.
- Ubuntu Python 3.12: 446 passed, 2 skipped.
- Ubuntu Python 3.13: 446 passed, 2 skipped.
- Windows Python 3.12: 442 passed, 6 skipped.
- Windows Python 3.13: 442 passed, 6 skipped.
- macOS Python 3.12: 444 passed, 4 skipped.
- macOS Python 3.13: 444 passed, 4 skipped.
- PostgreSQL integration: 2 passed (tenant isolation, admin status, sessions).
- Package build/smoke test and dependency audit: success on all four Ubuntu/Windows matrix jobs.
- Windows installer verify/build/smoke test: success; artifact is available from Actions run 49994962089.


## Cloud worker — obecny zakres i uruchomienie
- Start ręczny: `python -m api.cloud_worker` (w środowisku zainstalowanym przez `pip install ".[cloud]"`).
- Wymagane środowisko: ten sam `DATABASE_URL` PostgreSQL/TLS co API. Opcjonalnie `ASTRA_WORKER_POLL_SECONDS` (2–60 s; domyślnie 5) i `ASTRA_WORKER_ID`.
- Zadanie intake jest dodawane atomowo przy zapisie zamówienia. Wiele instancji workera może działać równolegle; PostgreSQL serializuje claim przez `SKIP LOCKED`.
- Dzierżawa zadania trwa domyślnie 300 s; wygasłe zadania wracają do kolejki, a maksymalna liczba prób wynosi 5. Wynik zapisuje się w `cloud_jobs.result`; poprawne zadanie przełącza zamówienie z `new` na `reviewed`.
- To nie jest jeszcze autonomiczna realizacja usług: handler nie uruchamia generatora stron/aplikacji, nie uruchamia kodu dostarczonego przez klienta i nie korzysta z modelu AI.
- Worker nie jest dodany do darmowego Render Blueprint. Render Free Web Service usypia po bezczynności i nie zapewnia stale działającego procesu tła. Dedykowany worker 24/7 wymaga hostingu, który utrzymuje proces tła; nie tworzymy płatnego zasobu bez zgody użytkownika.


## Customer and administrator panel

The panel at `/panel/` displays the complete saved order brief, requirements and estimate. Administrator view additionally displays the customer's account email and can update the order status. Customer-visible text is inserted through DOM `textContent` rather than HTML parsing. An active same-tab session is restored after a page reload using the session cookie and CSRF token held in `sessionStorage`; passwords are never persisted.

## Backup and restore (manual operator procedure)

The repository includes two PostgreSQL client scripts for a private, manual backup workflow:

- scripts/cloud-backup.sh [backup-directory] requires DATABASE_URL, pg_dump, and pg_restore. It writes a custom-format dump outside the repository by default ($HOME/astra-cloud-backups), applies restrictive directory/file permissions, verifies that the dump can be listed, and writes a SHA-256 sidecar.
- scripts/cloud-restore.sh BACKUP.dump verifies the checksum and archive structure before doing anything destructive. It requires ASTRA_RESTORE_DATABASE_NAME to equal the database name in DATABASE_URL and ASTRA_RESTORE_CONFIRM=RESTORE:<database-name>. It then runs pg_restore --clean --if-exists; this replaces database objects and must only be used after verifying the target and preserving a current backup.

Backup: set DATABASE_URL privately in the shell, then run bash scripts/cloud-backup.sh. Do not paste the connection string into chat or commit it.

Restore is destructive. Set DATABASE_URL to the intended target, ASTRA_RESTORE_DATABASE_NAME to its exact database name, and ASTRA_RESTORE_CONFIRM to RESTORE:<exact-database-name>; then run bash scripts/cloud-restore.sh with the dump path. Test only against a separate empty database, never against the only production database.

These scripts do not create an automatic schedule, upload backups to a second provider, encrypt the dump independently, or prove that a live provider backup is recoverable. Keep backup files private and encrypted at rest using the host's disk encryption. Before accepting real customer data, run a restore into a separate test database and verify application login, order counts and tenant isolation.

## Additional cloud readiness safeguards

- /healthz now performs a database SELECT 1; Render should mark the service unhealthy if PostgreSQL is unavailable.
- The panel exposes the saved deterministic intake-review result and its next-action/missing-information summary to the authenticated customer and administrator.
- Session cookies use SameSite=Lax; configured origins containing user-info are rejected.
- Administrator bootstrap fails closed if the configured email already belongs to a customer or if the supplied environment password differs from the existing admin password. To rotate an administrator password, use a separately reviewed administrative procedure rather than expecting an environment change to silently overwrite it.
- Expired sessions are cleaned during new session creation.
- Authentication throttling is process-local, not shared across instances; use a trusted edge/WAF or distributed limiter before scaling beyond one web process.

## Final CI verification — operational hardening (2026-12-17)

The final code changes in this hardening batch were verified by GitHub Actions:

- Astra tests, run 50171666114, commit 75a130d35f5653f8d98221537bad17a18951ca86:
  - Ubuntu Python 3.12: 473 passed, 6 skipped.
  - Ubuntu Python 3.13: 473 passed, 6 skipped.
  - Windows Python 3.12: 469 passed, 10 skipped.
  - Windows Python 3.13: 469 passed, 10 skipped.
  - PostgreSQL cloud integration: 6 passed.
- macOS compatibility, run 50171666331:
  - Python 3.12: 471 passed, 8 skipped.
  - Python 3.13: 471 passed, 8 skipped.
- Windows installer, run 50171517985:
  - verification and installer build succeeded;
  - installer launched successfully in smoke test;
  - silent uninstall succeeded and preserved user data outside the application install directory.
  - artifact ID 17171171384, 20,184,332 bytes; expires 2026-12-31.
- Dependency audit in the Python matrix reported no known vulnerabilities in audited third-party dependencies. The local project package is not published to PyPI and is not covered by that index audit.
- The six PostgreSQL integration tests include job enqueue/claim/complete, exclusive claim, stale lease rejection, customer/admin bootstrap collision and password mismatch, and retrieval of the completed intake review.
- Workflow run links:
  - https://github.com/Shvvit/ai-agent/actions/runs/50171666114
  - https://github.com/Shvvit/ai-agent/actions/runs/50171666331
  - https://github.com/Shvvit/ai-agent/actions/runs/50171517985

These are CI results, not a live Render deployment, browser end-to-end acceptance, a physical-PC installation by the owner, or a provider backup/restore rehearsal. Stage 4 remains incomplete until the external hosting and owner-side acceptance gates are completed.


## Stan rzeczywistego provisioningu — 2026-12-17
- Neon Free: projekt astra-production został utworzony przez podłączone konto; PostgreSQL 17, region Frankfurt (aws-eu-central-1), domyślna gałąź main ma stan ready.
- Neon nie pozwolił na zmianę czasu usypiania compute na tym koncie; pozostawiono ustawienie domyślne dostawcy. Historia projektu: 6 godzin.
- Render: istniejący Astr to nadal Static Site pod https://astr-5fzi.onrender.com. Nie utworzono ani nie wdrożono nowego Web Service. Nie zmieniono istniejącej strony.
- Baza Neon nie jest jeszcze połączona z Render. Nie pobrano ani nie zapisano connection stringa w Render, nie ustawiono sekretów administratora i nie wykonano deploymentu.
- Kolejny krok wymaga osobnego zatwierdzenia utworzenia/deploymentu nowej usługi Render. Następnie sekrety należy ustawić bezpośrednio w panelu Render, nie w czacie. Pozostawić rejestrację publiczną wyłączoną.


## Marketing website refresh (2026-12-17)

- `web/index.html` is the public Render Static Site entry point. It now contains a responsive marketing presentation for websites, web apps and automations, demonstrative portfolio concepts (clearly labelled as demos), a delivery process, FAQ and a project brief builder.
- The public brief builder runs entirely in the visitor's browser and downloads a text file. It does not send data to Astra, store a lead, send email, create an order or provide a binding quote. Do not describe it as a working order submission form.
- `web/cloud-index.html` shares the visual design and links to `/zamowienie/` and `/panel/`, which are served only by the separate cloud Web Service when deployed.
- No fabricated customer testimonials, client names, completed case studies, business address, email address or performance claims are included. Add a real contact channel and legal/business identity before enabling real customer intake.
- The existing Render Static Site is connected to `work/pc-first-no-model`; commits to this branch may automatically publish `web/index.html`. This is the owner-approved visual refresh only; it does not deploy the cloud API or enable paid services.



## Order message API (initial backend)

- Authenticated customers can read and post messages only on orders they own; administrators can read and post on orders across tenants.
- Routes: `GET /api/cloud/orders/{order_id}/messages` and `POST /api/cloud/orders/{order_id}/messages` with JSON body `{"body":"..."}`.
- POST requires the existing session cookie and CSRF header. Requests are rate-limited per user; message bodies are trimmed, must contain 1–4,000 characters, and reject NUL bytes.
- Reads return at most 100 messages in chronological order. Missing and unauthorized parent orders share the same 404 response.
- Local WSGI route/session/CSRF tests pass. PostgreSQL cross-tenant tests require Cloud CI. No panel UI, desktop UI, email/push notification, attachments or message retention policy is included yet.



## Shared Cloud abuse limits

The production PostgreSQL CloudStore applies atomic fixed-window budgets shared across instances: 30 authentication attempts per source IP per 15 minutes, 10 attempts per account per 15 minutes, and 10 public leads per source IP per 15 minutes. Only SHA-256 subject fingerprints are stored. Database errors fail closed. Process-local sliding-window limiters and bounded key tables remain as defense in depth. A two-instance PostgreSQL test is included and must pass in Cloud CI before this boundary is considered verified.


## Automated PostgreSQL restore rehearsal

The GitHub Actions Cloud integration job creates a disposable PostgreSQL database, runs the actual `cloud-backup.sh` script, changes a test row, restores the custom-format dump using the explicit database-name confirmation and verifies the original row. The temporary database is dropped in a `finally` block. This verifies the script roundtrip in an isolated CI service; it is not a restore rehearsal for an owner's hosted database and does not establish production RPO/RTO.


## Backup/restore verification in CI (2027-01-02)
- The Cloud integration workflow now runs the real backup and restore scripts against a disposable PostgreSQL 16 database using matching PostgreSQL 16 client tools.
- It verifies the SHA-256 sidecar, rejects a mismatched database-name confirmation, rejects a tampered checksum without changing target data, then restores the valid dump and verifies the original row.
- Exact-SHA CI on c593b29afe93fa196160a5baa945ee5a3dbade19: push run 53288876429 and PR run 53288880115 PASS.
- This validates the scripts in CI only. It does not replace an owner-operated production restore rehearsal, backup retention policy validation or measured RPO/RTO.
