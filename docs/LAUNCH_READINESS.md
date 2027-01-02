# Astra — lista gotowości do publicznego przyjmowania klientów

Status: NOT READY FOR PUBLIC CUSTOMER DATA

## Dane wymagane od właściciela
Uzupełnij przed włączeniem publicznej rejestracji lub formularzy:
- Pełna nazwa osoby lub podmiotu będącego administratorem danych.
- Adres kontaktowy administratora (adres e-mail przeznaczony do spraw prywatności i obsługi klientów).
- Adres siedziby lub adres do doręczeń, jeżeli wymagają go właściwe przepisy i forma działalności.
- Kraj prowadzenia działalności i właściwa forma prawna.
- Kto faktycznie realizuje zamówienia i kto ma dostęp do danych.
- Rzeczywiste okresy przechowywania zapytań, kont, wiadomości i kopii zapasowych.
- Kanał obsługi żądań dostępu, sprostowania, usunięcia i pozostałych praw osób.
- Zakres danych wymaganych do wyceny i realizacji usługi.

## Dokumenty i procedury
- Polityka prywatności z prawdziwymi danymi administratora, celami i podstawami przetwarzania, odbiorcami/podwykonawcami, transferami, retencją i prawami osób.
- Regulamin/warunki zleceń: zakres, akceptacja wyceny, terminy, poprawki, odbiór, reklamacje, odpowiedzialność i zasady płatności.
- Procedura usuwania kont i danych oraz obsługi żądań klientów.
- Procedura incydentu bezpieczeństwa i ograniczenia dostępu.
- Przetestowany eksport, backup i odtworzenie bazy.
- Uzgodniony kanał kontaktowy oraz dane firmy/wykonawcy na stronie.

## Bezpieczne ustawienia domyślne
- `ASTRA_PUBLIC_REGISTRATION_ENABLED=false`.
- Nie zbieraj prawdziwych danych klientów, dopóki powyższe informacje nie zostaną uzupełnione i sprawdzone.
- Nie publikuj fikcyjnych danych firmy, adresu, opinii, referencji ani gwarancji.
- Nie aktywuj płatności, automatycznego kontaktu ani wysyłania ofert bez osobnej zgody.
- Sekrety i connection stringi przechowuj wyłącznie w zmiennych środowiskowych dostawcy hostingu; nigdy w czacie, commitach ani plikach publicznych.

## Granice obecnej wersji
Cloud panel i kolejka przyjmowania zamówień są zaimplementowane, ale obecny worker wykonuje tylko deterministyczną analizę formularza. Nie tworzy jeszcze gotowych aplikacji ani stron, nie wykonuje kodu klienta, nie korzysta z AI i nie wysyła wiadomości. Darmowy Render Web Service może zasypiać, a Neon Free ma limity i nie oferuje harmonogramu automatycznych backupów. Nie jest to jeszcze gwarantowana usługa produkcyjna 24/7.

Weryfikacja prawna i podatkowa zależy od rzeczywistych danych właściciela, kraju i modelu działalności. Ten dokument jest checklistą techniczną, a nie poradą prawną.


## Publiczny origin Cloud i adresy płatności PayPal/Stripe
Konfiguracja `ASTRA_ALLOWED_ORIGIN` oraz `ASTRA_PUBLIC_BASE_URL` wymaga HTTPS, portu 443, braku danych logowania, ścieżki aplikacji, query i fragmentu. Adresy return/cancel PayPal i Stripe przechodzą wspólną walidację publicznego HTTPS; odrzucane są prywatne/loopback/link-local IP, lokalne suffixy DNS, malformed hosty, dane logowania, niestandardowe porty i fragmenty. Linki checkout/approval zwrócone przez providerów są dodatkowo ograniczone do ich oczekiwanych hostów i ścieżek.

Walidacja DNS jest syntaktyczna i nie wykonuje zapytania DNS. Nie chroni przed zmianami rekordów DNS ani DNS rebinding; konfiguracja produkcyjna nadal wymaga zaufanego publicznego hostname, kontroli DNS po stronie wdrożenia i oddzielnego audytu sieci. Nie jest to potwierdzenie gotowości do przyjmowania prawdziwych płatności.

## Cloud worker lease fencing
Każde przejęcie zadania otrzymuje nowy losowy token dzierżawy. Worker musi przekazać token konkretnego przejęcia przy zapisie wyniku/błędu; sam identyfikator procesu nie wystarcza. Chroni to przed spóźnionym workerem po wygaśnięciu i ponownym przejęciu zadania. Nadal obowiązuje semantyka at-least-once dla skutków zewnętrznych; worker nie wykonuje kodu klienta ani kontaktu z klientem.



## Cloud tenancy, rate limiting and messaging — known gaps

- Customer order listing and PayPal capture lookup are scoped to both tenant and customer identifiers. A new PostgreSQL regression covers the PayPal capture lookup boundary; it must still pass in Cloud/PostgreSQL CI.
- Cloud authentication and public-lead requests now use atomic PostgreSQL fixed-window counters shared across CloudStore instances; only SHA-256 subject fingerprints are persisted, and database failures fail closed. Existing bounded per-process sliding-window limiters remain as defense in depth. A two-instance PostgreSQL regression has been added but still requires Cloud CI execution.
- A basic customer/admin message API now exists: authenticated GET/POST under `/api/cloud/orders/{order_id}/messages`, parent-order ownership checks, admin access, CSRF for writes, per-user rate limiting, 4,000-character body cap and a 100-message read cap. Local route tests pass; PostgreSQL cross-tenant E2E is awaiting CI. There is no desktop/web UI or notification delivery yet.
- These gaps keep the Cloud product from being considered production-ready for public customer data.



## Release workflow safety — 2026-12-28

Tag push uruchamia wyłącznie macierz weryfikacyjną. Job publikujący GitHub Release jest uruchamiany tylko dla ręcznego `workflow_dispatch` z wymaganym `confirm_publish=true`. Ta zmiana zapobiega automatycznej publikacji po utworzeniu tagu. Nie oznacza zgody na release, wdrożenie produkcyjne ani aktywację płatności.

## Local verification checkpoint — 2026-12-28

Po dodaniu testów rotacji sesji/logout, odrzucania zduplikowanych kluczy JSON i współbieżnej alokacji Treasury lokalny pełny zestaw: 1 367 passed, 23 skipped, 0 failed. `compileall`, module catalog i JavaScript syntax PASS. CI dla nowego kodowego SHA: Linux i Cloud/PostgreSQL PASS; Windows/macOS oczekują na wynik. Public customer-data readiness pozostaje NOT READY.



## Owner and platform acceptance gates

The local source suite currently reports 1,368 passed and 25 skipped. Skips include PostgreSQL-backed tests because no local `DATABASE_URL` is configured; those cases must pass in the dedicated PostgreSQL CI job. The current branch's latest cross-platform CI was still queued/in progress at the last check.

The sandbox package provides capability checks, approval gates, bounded input/output and private job directories, but it does not yet provide a hardened OS process/network/resource isolation boundary. Do not execute untrusted customer code or treat this as a production sandbox.

Parallel specialist execution waits for all already-started Python threads to finish when one fails. Python threads cannot be safely force-killed; strict per-role timeouts/cancellation require a separately isolated subprocess/worker design.

The owner must still perform PC acceptance and a production-like restore rehearsal with measured RPO/RTO, provide the real legal/privacy operator details, and explicitly approve any release or deployment. The release workflow now requires manual confirmation before publishing.


## CI regression follow-up — 2026-12-28

The latest PostgreSQL integration run exposed a test-only type mismatch: psycopg returns a native UUID object while the registration helper returns a string identifier. The session test now normalizes both values before comparison. This does not change production authentication behavior. The fix must pass the complete Cloud/PostgreSQL and cross-platform workflows on one exact commit before the CI gate is considered green. Public customer-data readiness remains NOT READY; owner-PC acceptance, production-like restore/RPO/RTO, OS-level isolation and legal/privacy operator inputs are still required.


## Owner acceptance evidence — 2026-12-28

The operational checklist is maintained in [OWNER_ACCEPTANCE.md](OWNER_ACCEPTANCE.md). It covers owner-PC acceptance, local SQLite recovery, isolated PostgreSQL recovery, OS sandbox boundaries and the real legal/privacy operator inputs. CI cannot substitute for these owner-controlled drills. Do not restore into production as part of acceptance; use a separate test database and record measured RPO/RTO. Public customer-data readiness remains NOT READY until every applicable gate is evidenced and reviewed.
