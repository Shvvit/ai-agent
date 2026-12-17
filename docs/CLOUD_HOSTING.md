# Astra Cloud — hosting i wdrożenie

## Architektura
- `api/cloud_server.py` serwuje na jednym originie stronę `web/cloud-index.html`, konfigurator `apps/web/`, panel `/panel/` i chmurowe API. Istniejący Render Static Site nadal publikuje `web/index.html` bez linków do tras backendu.
- `api/cloud.py` zapewnia PostgreSQL-only storage, rejestrację, logowanie, sesje, CSRF, tenant isolation i zamówienia.
- `api/server.py` pozostaje lokalnym serwerem developerskim/desktopowym i nadal blokuje publiczne bindy.
- `api/cloud_client.py` udostępnia klienta HTTPS dla aplikacji PC.
- `api/cloud_worker.py` obsługuje trwałą kolejkę PostgreSQL dla zadań `order_intake_review`. Każde nowe zamówienie tworzy zadanie w tej samej transakcji co rekord zamówienia. Worker pobiera zadania z blokadą `FOR UPDATE SKIP LOCKED`, używa dzierżaw, odzyskuje wygasłe zadania, ponawia błędy z backoffem i kończy po pięciu próbach. Obecny handler tworzy wyłącznie deterministyczny brief intake; nie generuje jeszcze produktów, nie wykonuje kodu klienta, nie wywołuje AI ani nie kontaktuje się z klientem.

## Bezpieczeństwo
- Hasła: PBKDF2-HMAC-SHA256 z unikalną solą; sesje: losowe tokeny, w bazie przechowywany tylko SHA-256; cookie HttpOnly/SameSite=None/Secure.
- Żądania modyfikujące wymagają tokena CSRF. Origin przeglądarki jest ograniczony do `ASTRA_ALLOWED_ORIGIN`; CORS dopuszcza wyłącznie ten origin i credentials.
- Logowanie i rejestracja mają limit 10 prób na 15 minut na parę adres IP + konto.
- Publiczna rejestracja tworzy wyłącznie rolę customer, wymaga zgody użytkownika i jest domyślnie wyłączona przez `ASTRA_PUBLIC_REGISTRATION_ENABLED=false`. Włącz ją dopiero po publikacji zatwierdzonej polityki prywatności i retencji. Administrator jest provisionowany z `ASTRA_ADMIN_EMAIL` i `ASTRA_ADMIN_PASSWORD` (minimum 16 znaków).
- Klienci widzą tylko własne zamówienia. Admin może przeglądać wszystkie i zmieniać statusy.
- Brak płatności, wysyłki e-mail, publicznego uploadu, inference, zdalnego wykonywania kodu i automatycznych publikacji. Worker przetwarza tylko ściśle określony typ zadania, a nie dowolny kod lub payload klienta.
- Załączniki są wyłącznie lokalnym podglądem przeglądarki; nie są wysyłane do serwera.

## Render i koszty
Blueprint `render.yaml` deklaruje jeden darmowy Web Service. `DATABASE_URL` jest celowo ręczną zmienną — nie tworzymy bazy automatycznie, bo darmowy Render Postgres wygasa po 30 dniach i nie zapewnia backupów. Darmowy Web Service zasypia po 15 minutach bez ruchu, może wstawać około minuty później, a jego dysk jest ulotny. Darmowe Background Workers nie są dostępne; wymagają płatnego compute. Dlatego nie wdrażamy workera 24/7 ani nie tworzymy płatnych zasobów. `DATABASE_URL` musi wskazywać zewnętrzny PostgreSQL z trwałością i backupem.
Zdalny PostgreSQL musi używać TLS (`sslmode=require` lub mocniejsze); wyjątek bez TLS dotyczy wyłącznie localhost w testach. Usługa nie startuje bez `DATABASE_URL`, `ASTRA_ALLOWED_ORIGIN` (dokładny HTTPS origin bez ścieżki), `ASTRA_ADMIN_EMAIL` i `ASTRA_ADMIN_PASSWORD`. To celowe fail-closed dla konfiguracji produkcyjnej. Rejestracja pozostaje wyłączona, dopóki polityka prywatności nie będzie gotowa. Sekretów nie umieszczaj w repo.
Deploy nie został wykonany, nie skonfigurowano sekretów ani trwałej bazy.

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
