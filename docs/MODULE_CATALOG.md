# Astra City — katalog modułów

Źródło statusów: `core/module_catalog.py`. Katalog jest opisowy — nie uruchamia usług ani nie włącza funkcji.

## Podsumowanie

- Moduły: 14
- Lokalnie gotowe: 1
- Częściowe: 12
- Wyłączone: 1
- Planowane: 0
- Wskaźnik `fully_ready_percent` z kodu katalogu: 7,1% (liczy wyłącznie moduły `ready_local`, nie sumę funkcji częściowych).

Status `partial` oznacza, że istnieją działające funkcje, ale co najmniej jeden istotny zakres lub warunek odbioru pozostaje nieukończony. `disabled` oznacza, że funkcja wymaga jawnej konfiguracji/aktywacji.

## Moduły

### 1. Astra Core — `core` — READY_LOCAL
Lokalny rdzeń zadań, polityk, diagnostyki, obsługi błędów i zdarzeń procesowych z opcjonalną historią SQLite.

- Działa: silnik zadań i odzyskiwanie przerwanych zadań, lokalny stan SQLite, diagnostyka zasobów, polityki i błędy, ograniczona magistrala zdarzeń oraz dziennik SQLite.
- Braki: brak jednego centralnego, wersjonowanego kontraktu wszystkich modułów; brak trwałego rejestru stanu modułów; dziennik historii nie jest kolejką i nie gwarantuje dostawy co najmniej raz.

### 2. AI Gateway — `ai_gateway` — DISABLED
Adapter zdalnego modelu i kontrola budżetu; połączenia AI pozostają domyślnie wyłączone.

- Działa: klient zdalnego API, rejestr modeli i konfiguracja, rezerwacja oraz rozliczanie lokalnego szacunku kosztów.
- Braki: brak aktywnego dostawcy i kluczy; brak potwierdzonego limitu po stronie dostawcy; brak testu E2E z rzeczywistym kontem.

### 3. Pamięć i wiedza — `memory` — PARTIAL
Jawna pamięć sesji w RAM i pamięć projektowa w lokalnym SQLite z deterministycznym wyszukiwaniem.

- Działa: ograniczona pamięć sesji, pamięć projektowa, deterministyczny ranking tekstowy, jawne usuwanie i walidacja rozmiarów, konfigurowalna polityka TTL domyślnego i per rodzaj wpisu.
- Braki: brak automatycznego zapisu rozmów; brak cyklicznego workera sprzątającego wygasłe wpisy i jawnej konfiguracji retencji przez operatora; embeddingi i inference wyłączone.

### 4. Agenci i narzędzia — `agents` — PARTIAL
Rejestr AgentManager, BaseAgent i Planner; siedem ról specjalistycznych można aktywować po konfiguracji AI Gateway.

- Działa: rejestr agentów ze stanami ready/disabled/planned; jawne włączanie/wyłączanie; sekwencyjna i ograniczona równoległa orkiestracja do trzech niezależnych specjalistów bez narzędzi workspace; lokalna historia SQLite z checkpointami każdego ukończonego kroku, heartbeat lease i bezpiecznym wznowieniem wyłącznie niedokończonych ról; wspólny rejestr pięciu narzędzi.
- Braki: definicje i aktywacja agentów pozostają procesowe; brak automatycznej idempotencji skutków zewnętrznych; brak niezależnych konfiguracji modeli i budżetów per rola.

### 5. Fabryka produktów — `product_factory` — PARTIAL
Lokalny pipeline produktów generuje deterministyczne statyczne aplikacje wielosekcyjne z walidowanego manifestu oraz paczki przekazania.

- Działa: cykl produktu, generowanie statycznego HTML, deterministyczne QA, wersjonowanie artefaktów, ZIP v1/v2, manifest, weryfikacja integralności i ograniczony podgląd assets; POSIX descriptor-relative traversal; Windows handle-pinned file reads i enumeracja katalogów przez GetFileInformationByHandleEx; odrzucanie symlinków, junctions, reparse points, plików specjalnych i wielokrotnych hardlinków.
- Braki: brak dynamicznego backendu, bazy danych aplikacji i sklepów; brak integracji i płatności sklepowych; brak automatycznego browser E2E i ręcznego odbioru responsywności; wdrożenie wymaga ręcznego zatwierdzenia.

### 6. CRM — `crm` — PARTIAL
Lokalny CRM obejmuje leady, aktywności, szkice ofert i append-only rejestr decyzji oraz rewizji zakresu.

- Działa: rejestr leadów, historia aktywności, ocena kompletności, zadania sprzedażowe i szkice propozycji; jawne potwierdzenie decyzji APPROVE/REJECT; migawki SHA-256 zakresu i oferty; append-only rejestr rewizji, który nie nadpisuje wcześniej zatwierdzonego zakresu.
- Braki: brak umów i podpisów elektronicznych klienta; brak dowodu zewnętrznej akceptacji klienta; brak automatycznej komunikacji i zewnętrznej synchronizacji CRM.

Rejestr jest lokalnym potwierdzeniem decyzji właściciela, a nie podpisem klienta ani poradą prawną. Wysłanie oferty i uzyskanie zgody klienta nadal wymaga osobnego, ręcznego procesu.

### 7. Centrum finansowe — `finance` — PARTIAL
Lokalny rejestr i plan podziału zysku; nie jest rachunkiem bankowym ani portfelem płatniczym.

- Działa: ręcznie potwierdzana księga przychodów/kosztów, podgląd podziału środków, PayPal Sandbox OAuth i idempotentne tworzenie zamówień, oficjalna weryfikacja webhooków i idempotentne rozliczenie capture w PostgreSQL.
- Braki: brak skonfigurowanego konta i zewnętrznego testu PayPal Sandbox; brak aktywnych płatności live; brak pełnego uzgadniania opłat/zwrotów/sporów/wypłat; brak automatycznych transferów.

### 8. Infrastruktura — `infrastructure` — PARTIAL
Istnieją narzędzia lokalne i konfiguracje usług, ale brak potwierdzonego kompletnego środowiska produkcyjnego.

- Działa: konfiguracja usług i zmiennych środowiskowych, lokalne kopie zapasowe i procedury odtwarzania, pliki konfiguracyjne hostingu.
- Braki: brak potwierdzonego live backendu i pełnego monitoringu; brak przećwiczonego odtworzenia produkcyjnej bazy; brak gwarantowanej dostępności 24/7.

### 9. Security Center — `security` — PARTIAL
Lokalne zabezpieczenia i ograniczony sandbox; pokrycie platform i testów adversarialnych jest niepełne.

- Działa: zatwierdzenia jednorazowe, kontrola ścieżek, łańcuch audytu i izolacja wykonania na wspieranym Linux.
- Braki: brak równoważnego sandboxa OS dla Windows/macOS; brak pełnego centralnego panelu zdarzeń i reakcji; wymagane dalsze testy adversarialne i odzyskiwania.

### 10. Automation Center — `automation` — PARTIAL
Lokalny harmonogram i worker obsługują ograniczone, jawnie zarejestrowane zadania.

- Działa: trwały harmonogram SQLite, dzierżawy, retry, odzyskiwanie, jawne handlery, bezpieczny podgląd metadanych, pause/resume, reschedule, cancel i dead-letter/retry.
- Braki: brak pełnego edytora wieloetapowych workflow; brak niezawodnych kanałów powiadomień zewnętrznych; skutki uboczne handlerów wymagają idempotencji.

### 11. Analytics — `analytics` — PARTIAL
Wybrane raporty biznesowe, budżetowe i zasobowe.

- Działa: raport sprzedaży i kompletności leadów, budżet modeli, CPU/RAM/dysk, lokalny snapshot KPI oraz historia/trendy zagregowanych KPI bez PII.
- Braki: brak pełnej atrybucji rentowności end-to-end; brak wykresów trendów KPI w panelu.

### 12. Astra Cloud i panel — `cloud` — PARTIAL
Kod API, panelu i obsługi zgłoszeń istnieje, ale dostępność backendu i pełny proces klienta wymagają osobnej weryfikacji wdrożenia.

- Działa: kod API i panelu administratora, walidacja zgłoszeń, kontrola dostępu, integracja PostgreSQL w testach.
- Braki: brak potwierdzonego wdrożenia produkcyjnego; brak pełnego przeglądarkowego E2E; brak gotowości prawnej do prawdziwych danych klientów.

### 13. Instalacja PC-first i aktualizacje — `installation` — PARTIAL
Istnieją CLI, aplikacja desktopowa i instalatory; odbiór na fizycznym komputerze użytkownika nie został potwierdzony.

- Działa: pakiet CLI/desktop, skrypty instalacji i deinstalacji, testy kompatybilności w CI.
- Braki: brak testu akceptacyjnego na komputerze użytkownika; brak kompletnego, podpisanego kanału aktualizacji i migracji.

### 14. Knowledge i Developer Experience — `devex` — PARTIAL
Repozytorium ma testy, CI i dokumentację, ale roadmapa i część modułów szkieletowych wymagają uporządkowania.

- Działa: GitHub Actions dla testów/kompatybilności, dokumentacja architektury/instalacji/bezpieczeństwa, rejestr stanu i changelog; testy statyczne demo sprawdzają lokalne cele plików i kotwic bez wychodzenia poza katalog `web/`.
- Braki: brak automatycznego raportu pokrycia i macierzy gotowości; część historycznych wpisów wymaga porządkowania; brak automatycznego audytu driftu dokumentacji względem kodu.

---

## Product Factory — aktualizacja ZIP v2

Status modułu należy oceniać razem z całym cyklem produktu, a nie samą obecnością prymitywów ZIP. ZIP v2 jest zintegrowany z BusinessPipeline i CLI:
- tworzenie: `/product-package-v2 <product_id>`;
- weryfikacja: `/product-package-v2-verify <product_id>`;
- zasoby: ograniczone pliki z `products/<id>/assets/`, bez akceptowania symlinków;
- QA: tworzenie wymaga zatwierdzonego stanu produktu i ponownej kontroli artefaktu;
- kompatybilność: v1 pozostaje osobną ścieżką i nie jest automatycznie migrowane.

Ograniczenia: brak automatycznego wysyłania, hostingu, publikacji i wdrożenia. Skanowanie drzewa assets odrzuca symlinki i pliki specjalne oraz ogranicza liczbę katalogów do 512, wpisów katalogowych do 640 i głębokość do 16. Testy listowania i ZIP v2 przeszły pełne CI dla commita `3a518b6`; ręczna akceptacja procesu dostarczenia pozostaje wymagana.


### Reguła nazwy manifestu ZIP v2
Zarezerwowana jest wyłącznie główna ścieżka `manifest.json` (case-insensitive). Zagnieżdżone zasoby o tej samej nazwie bazowej, np. `assets/MANIFEST.JSON`, są dozwolone, ponieważ nie zastępują manifestu archiwum. Potwierdzenie testem integracyjnym: PASS w CI dla commita `3a518b6`.

### Testy integracyjne assets ZIP v2
Testy obejmują pusty katalog assets (bez sztucznych wpisów katalogowych) oraz zachowanie pełnej ścieżki względnej dla zagnieżdżonych zasobów. Odbiór zależy od zielonego CI dla końcowego SHA.


### Podgląd zasobów Product Factory
CLI `/product-assets <id>` wyświetla bezpieczne metadane zasobów lokalnych (ścieżka, rozmiar, SHA-256). Lista nie wykonuje plików, odrzuca symlinki i pliki specjalne oraz egzekwuje limity eksportu.


### Spójność snapshotu assets
Paczka ZIP v2 jest budowana z bajtów odczytanych do pamięci. Modyfikacja pliku źródłowego po odczycie nie powinna zmienić bieżącego eksportu; test regresji został dodany i oczekuje na CI dla commita testowego.


### Odbiór snapshotu i granic assets
Test stabilności snapshotu przeszedł trzy wymagane workflow dla commita `57b9a51` (Astra tests, macOS compatibility, Windows installer). Dodatkowe testy limitów i złośliwych obiektów systemu plików są w trakcie odbioru na kolejnym SHA.


### Kolizje nazw assets
Automatyczny collector ZIP v2 i podgląd assets sprawdzają unikalność ścieżek po `casefold()`; status odbioru tej poprawki zależy od pełnego CI nowego SHA.


## Agenci i narzędzia — równoległa orkiestracja

Siedem ról specjalistycznych może być aktywowanych po konfiguracji AI Gateway. Sekwencyjna komenda `/orchestrate` pozostaje bez zmian; `/orchestrate-parallel` uruchamia maksymalnie trzy niezależne instancje specjalistów bez narzędzi workspace. Wyniki są ograniczone i zwracane w kolejności ról. Trwały rejestr delegacji i niezależne konfiguracje modeli per rola pozostają poza zakresem tej poprawki.


### Cloud authentication throttling — 2026-12-26
Cloud login/registration now has independent bounded process-local limits per normalized account (10/15 min) and source IP (30/15 min). Each has a 4,096-key cap and fails closed for new keys at capacity. Regression tests cover rotating account names and source IPs. This strengthens the module but does not change `cloud` from PARTIAL: distributed rate limiting, full browser E2E and deployment/legal acceptance remain outstanding.


## Automatyczna kontrola spójności

Uruchom `python scripts/check_module_catalog.py`, aby porównać klucze modułów, statusy i podsumowanie z `core/module_catalog.py`. Test regresyjny sprawdza zarówno poprawny katalog, jak i wykrywanie rozbieżności.


## Stan potwierdzony — 2026-12-26

- Automatyczny audyt driftu dokumentacji katalogu modułów jest zaimplementowany w `scripts/check_module_catalog.py`; lokalny test na źródle SHA `57f9832` zakończył się komunikatem `Module catalog OK: 14 modules and summary match code.`
- POSIX Product Factory asset traversal ma descriptor-relative hardening i testy wyścigów. Windows używa teraz natywnych uchwytów CreateFileW dla workspace, katalogu produktu i plików; odrzuca final/parent reparse points oraz sprawdza final path i identity przed/po odczycie. Pełne handle-relative directory enumeration pozostaje otwarte.
- PayPal Sandbox adapter, OAuth, Orders v2, capture, weryfikacja webhooków i idempotentne rozliczenie PostgreSQL są zaimplementowane. Zewnętrzny Sandbox E2E i płatności Live pozostają wyłączone.


## Product Factory — Windows handle hardening, SHA 342f279

- Windows file reads pin the trusted workspace and product directory handles, reject reparse points, verify the final path remains inside the product root, and compare file identity/size/mtime before and after the read.
- Windows tests cover final file symlinks, parent directory symlinks, product-root reparse points, directory reparse points and regular file reads.
- Windows asset enumeration uses GetFileInformationByHandleEx FileIdBothDirectoryInfo on pinned directory handles, validates nested directory final paths and rejects reparse-point/device entries. The junction path guard also rejects junction components before resolving the confined path.


## Uzupełnienie bezpieczeństwa — 2026-12-26

- POSIX i Windows Product Factory file readers odrzucają pliki z wieloma hardlinkami; Windows korzysta z nNumberOfLinks zwracanego przez GetFileInformationByHandle.
- Orkiestracja agentów zapisuje checkpoint każdego ukończonego kroku, odnawia lease i wznawia wyłącznie role bez wyniku; automatyczna idempotencja zewnętrznych skutków nadal wymaga osobnego kontraktu.


## Generator statycznych aplikacji — 2026-12-26

Product Factory udostępnia `BusinessPipeline.build_static_application(product_id, specification)`. Kontrakt `business/static_application.py` przyjmuje manifest schema v1: język PL/EN, jeden z czterech lokalnych motywów, 1–8 widoków z identyfikatorami kotwic, ograniczone sekcje i listy punktowane oraz bezpieczne CTA (istniejąca kotwica lub HTTPS). Generator renderuje deterministyczny pojedynczy dokument HTML bez JavaScript, formularzy i zewnętrznych zasobów. `assets/application-manifest.json` wiąże specyfikację i HTML przez SHA-256 i trafia do paczki ZIP v2. To statyczna aplikacja bez backendu, kont użytkowników, zapisu danych ani sklepowych płatności; te zakresy pozostają jawnie nieobsługiwane.


Treasury regression tests use the current UTC month to match the UTC timestamps assigned by the finance ledger; this is a test-fixture correction, not a change to runtime accounting.
