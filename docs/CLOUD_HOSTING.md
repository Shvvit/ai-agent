# Astra Cloud — hosting i wdrożenie

## Architektura
- `api/cloud_server.py` serwuje na jednym originie stronę `web/`, konfigurator `apps/web/`, panel `/panel/` i chmurowe API.
- `api/cloud.py` zapewnia PostgreSQL-only storage, rejestrację, logowanie, sesje, CSRF, tenant isolation i zamówienia.
- `api/server.py` pozostaje lokalnym serwerem developerskim/desktopowym i nadal blokuje publiczne bindy.
- `api/cloud_client.py` udostępnia klienta HTTPS dla aplikacji PC.
- `api/cloud_worker.py` jest szkieletem przyszłego workera; nie jest uruchamiany w darmowym blueprintie i nie wykonuje inference ani zadań klientów.

## Bezpieczeństwo
- Hasła: PBKDF2-HMAC-SHA256 z unikalną solą; sesje: losowe tokeny, w bazie przechowywany tylko SHA-256; cookie HttpOnly/SameSite=None/Secure.
- Żądania modyfikujące wymagają tokena CSRF. Origin przeglądarki jest ograniczony do `ASTRA_ALLOWED_ORIGIN`; CORS dopuszcza wyłącznie ten origin i credentials.
- Logowanie i rejestracja mają limit 10 prób na 15 minut na parę adres IP + konto.
- Publiczna rejestracja tworzy wyłącznie rolę customer, wymaga zgody użytkownika i jest domyślnie wyłączona przez `ASTRA_PUBLIC_REGISTRATION_ENABLED=false`. Włącz ją dopiero po publikacji zatwierdzonej polityki prywatności i retencji. Administrator jest provisionowany z `ASTRA_ADMIN_EMAIL` i `ASTRA_ADMIN_PASSWORD` (minimum 16 znaków).
- Klienci widzą tylko własne zamówienia. Admin może przeglądać wszystkie i zmieniać statusy.
- Brak płatności, wysyłki e-mail, publicznego uploadu, inference, zdalnego wykonywania kodu i automatycznych publikacji.
- Załączniki są wyłącznie lokalnym podglądem przeglądarki; nie są wysyłane do serwera.

## Render i koszty
Blueprint `render.yaml` deklaruje jeden darmowy Web Service. `DATABASE_URL` jest celowo ręczną zmienną — nie tworzymy bazy automatycznie, bo darmowy Render Postgres wygasa po 30 dniach i nie zapewnia backupów. Darmowy Web Service zasypia po 15 minutach bez ruchu, może wstawać około minuty później, a jego dysk jest ulotny. Darmowe Background Workers nie są dostępne; wymagają płatnego compute. Dlatego nie wdrażamy workera 24/7 ani nie tworzymy płatnych zasobów. `DATABASE_URL` musi wskazywać zewnętrzny PostgreSQL z trwałością i backupem.
Zdalny PostgreSQL musi używać TLS (`sslmode=require` lub mocniejsze); wyjątek bez TLS dotyczy wyłącznie localhost w testach. Usługa nie startuje bez `DATABASE_URL`, `ASTRA_ALLOWED_ORIGIN` (dokładny HTTPS origin bez ścieżki), `ASTRA_ADMIN_EMAIL` i `ASTRA_ADMIN_PASSWORD`. To celowe fail-closed dla konfiguracji produkcyjnej. Rejestracja pozostaje wyłączona, dopóki polityka prywatności nie będzie gotowa. Sekretów nie umieszczaj w repo.
Deploy nie został wykonany, nie skonfigurowano sekretów ani trwałej bazy.

## Ograniczenia przed uruchomieniem
- Obecny formularz wymaga zalogowania w `/panel/` i adresu e-mail zgodnego z kontem. Po zalogowaniu wraca do konfiguratora.
- Nie ma jeszcze pełnego połączenia desktop UI z chmurą (jest bezpieczny klient API), prywatnego object storage, wiadomości, maili, płatności, resetowania haseł ani weryfikacji e-mail.
- Brak polityki prywatności/retencji, danych firmy, procedury usuwania danych, backupów i monitoringu produkcyjnego.
- Agent cloud jest na tym etapie control-plane; bez osobno aktywowanego modelu nie generuje produktów i nie realizuje zleceń autonomicznie.
- Darmowy hosting jest demonstracyjny, nie gwarantuje 24/7 ani trwałości danych. Produkcyjny hosting wymaga świadomej decyzji o kosztach i dostawcy bazy.


## Existing Static Site compatibility
The existing Render Static Site continues to publish `web/index.html` and is kept free of links to backend-only routes. The new cloud Web Service serves `web/cloud-index.html` at its root, plus `/panel/`, `/zamowienie/` and the API. This prevents a push from breaking the currently hosted static site before the new Web Service is deployed and explicitly selected for cutover.
