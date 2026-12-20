# Astra AI — katalog 14 obszarów produktu

Status dokumentu: katalog utrzymywany na bieżąco dla gałęzi `work/pc-first-no-model`; statusy opisują stan kodu, nie gotowość produkcyjną.

Katalog jest rejestrem prawdziwego stanu implementacji, a nie obietnicą funkcji. CLI `/modules` pokazuje go użytkownikowi. `core.module_catalog` jest celowo opisowy: nie uruchamia agentów, workerów, sieci, płatności ani modeli i nie zmienia flag konfiguracyjnych.

## Statusy

- `ready_local` — podstawowy zakres działa lokalnie i ma pokrycie testami; nie oznacza gotowości produkcyjnej.
- `partial` — istnieje część funkcji, ale opisane luki blokują uznanie modułu za kompletny.
- `disabled` — kod może istnieć, ale funkcja pozostaje świadomie wyłączona.
- `planned` — brak działającej implementacji.

## Stan obszarów

| Obszar | Status | Działające podstawy | Główne braki |
|---|---|---|---|
| Astra Core | ready_local | silnik zadań, SQLite, diagnostyka, polityki, magistrala zdarzeń, opcjonalny ograniczony dziennik SQLite i bezpieczne kody błędów | wspólny kontrakt i trwały rejestr modułów; dziennik nie jest kolejką z gwarancją dostarczenia |
| AI Gateway | disabled | klient API, konfiguracja modeli, kontrola budżetu | brak aktywnego dostawcy i testu E2E; brak gwarancji limitu faktury |
| Pamięć i wiedza | partial | pamięć sesji w RAM, pamięć projektowa SQLite i deterministyczny retrieval | brak automatycznego zapisu rozmów; embeddingi wyłączone |
| Agenci i narzędzia | partial | AgentManager, BaseAgent, Planner, siedem ról specjalistycznych aktywowanych jawnie na tym samym modelu, sekwencyjna orkiestracja do trzech ról, rejestr narzędzi | brak niezależnych modeli/narzędzi i trwałych historii specjalistów; brak orkiestracji równoległej |
| Fabryka produktów | partial | pipeline, statyczny HTML, QA, ZIP handover z manifestem SHA-256 oraz lokalna weryfikacja integralności paczki | brak pełnej fabryki aplikacji/sklepów i pełnych testów E2E |
| CRM | partial | leady, aktywności, zadania oraz szkice ofert z decyzją draft/approved/rejected i stronicowaniem | brak pełnego obiegu umów i synchronizacji zewnętrznej |
| Centrum finansowe | partial | lokalna księga, skarbonka, kod Checkout | brak aktywnych płatności, rozliczeń netto, zwrotów i wypłat |
| Infrastruktura | partial | lokalne backupy, konfiguracje i skrypty | brak potwierdzonego kompletnego środowiska produkcyjnego i próby restore |
| Security Center | partial | approval, audit, path guards, sandbox Linux, bounded ownership markers, fixed sandbox PATH/env allowlist, thread-safe per-instance job capacity | brak globalnego cross-process quota, sandboxa OS Windows/macOS i race-free cleanup wobec złośliwego procesu tego samego użytkownika |
| Automation Center | partial | harmonogram SQLite, worker, retry i leases | brak pełnego edytora workflow i zewnętrznych powiadomień |
| Analytics | partial | raporty sprzedaży, budżet, snapshot zasobów i lokalny snapshot łączący CRM, projekty (licznik SQL bez ładowania opisów), produkty, księgę i podział zysku | historia KPI jest dostępna lokalnie z retencją 365 rekordów; brak pełnej atrybucji rentowności end-to-end i wykresów trendów w panelu |
| Astra Cloud i panel | partial | kod API, panelu i integracji PostgreSQL w testach | brak potwierdzonego live backendu, browser E2E i gotowości prawnej |
| Instalacja PC-first | partial | CLI, desktop, instalatory i CI | brak odbioru na komputerze użytkownika i pełnego kanału aktualizacji |
| Knowledge & Developer Experience | partial | CI, dokumentacja, roadmapa, stan projektu i changelog | brak automatycznego raportu pokrycia i macierzy gotowości; część historii wymaga porządkowania |

## Pamięć lokalna

`MemoryManager` łączy ograniczoną pamięć sesji w RAM z jawną pamięcią projektową w lokalnym SQLite. Wyszukiwanie jest deterministyczne i tekstowe. Rozmowy nie są zapisywane automatycznie, embeddingi są wyłączone. Wpisy projektowe obsługują opcjonalny TTL i jawne sprzątanie; domyślnie nie wygasają.

## Rejestr agentów i narzędzi

`AgentManager` rejestruje role i odmawia uruchomienia ról wyłączonych lub planowanych. Domyślny agent i planista pozostają wyłączeni, gdy AI Gateway nie jest skonfigurowany. `ToolRegistry` jest źródłem definicji pięciu narzędzi; `run_python` nie jest dostępne przez interfejs wywołań agenta. Polityka ToolPermissionPolicy egzekwuje klasy ryzyka; operacje zapisu wymagają jawnej jednorazowej zgody, a wszystkie operacje model-callable są audytowane przed wykonaniem.

## Zależności architektoniczne

- Core jest fundamentem pozostałych obszarów.
- Security jest wymaganiem dla AI Gateway, agentów, fabryki produktów, finansów, infrastruktury, automatyzacji, Cloud i instalacji.
- Memory wspiera agentów; AI Gateway pozostaje wyłączony, dopóki właściciel nie zdecyduje o aktywacji i nie ustawi limitów.
- CRM i Finance zasilają Analytics.
- Automation korzysta z Core i Security; jej handlery muszą być idempotentne.
- Cloud łączy Core, CRM i Finance, ale nie może omijać zabezpieczeń ani bramek prawnych.

## Ograniczenia i zasady

- Status `ready_local` nie jest deklaracją gotowości produkcyjnej.
- Nie włączamy AI, lokalnego inference, Ollama, dodatkowych modeli, płatnych usług ani automatycznego kontaktu.
- Nie aktywujemy Stripe Live, nie wykonujemy transakcji i nie wdrażamy produkcyjnie bez osobnej zgody.
- Prawdziwe dane klientów pozostają zablokowane do czasu weryfikacji wymogów prawnych, prywatności i udziału rodzica/opiekuna.
- BOS jest osobnym, przyszłym etapem ograniczonym do autoryzowanego stagingu; nie jest częścią bieżącego katalogu.

## Kryterium ukończenia obszaru

Obszar można oznaczyć jako kompletny dopiero wtedy, gdy ma działające API/kontrakty, interfejs lub jawnie określony brak interfejsu, uprawnienia, logowanie i obsługę błędów, testy jednostkowe/integracyjne/bezpieczeństwa/regresji oraz dokumentację. Nie wolno podnosić statusu na podstawie samego istnienia pliku lub przycisku.


## Runtime cyklu życia modułów

`core.module_runtime.ModuleRuntime` zapewnia jawne, synchroniczne uruchamianie i zatrzymywanie modułów w jednym procesie. Adaptery `start/stop` są przekazywane jawnie; import modułu nie uruchamia usług ani sieci. Start uruchamia zależności w kolejności, a błąd uruchomienia wycofuje zależności uruchomione w ramach tej operacji. Nie można zatrzymać zależności, gdy działa jej bezpośredni moduł zależny. Błąd zatrzymania zachowuje stan `running`, ponieważ wynik operacji jest niepewny. Błąd startu wymaga jawnego `reset_failed` przed ponowną próbą.

Runtime jest pamięciowy, lokalny dla procesu i nie steruje jeszcze wszystkimi historycznymi punktami wejścia. Desktop composition root jawnie podłącza obecnie adaptery Core (ograniczony dziennik zdarzeń SQLite), Security (bramka integralności audit log) i Automation (istniejący SchedulerWorker). Nie uruchamia AI Gateway, Stripe ani zewnętrznych połączeń sieciowych.

Błąd startu uruchamia próbę sprzątania częściowo utworzonych zasobów przez hook `stop`. Jeżeli sprzątanie się nie powiedzie, moduł pozostaje w stanie `failed` z kodem `start_cleanup_failed`; szczegóły wyjątku nie trafiają do diagnostyki.


## Integracja runtime w desktopie
Desktop uruchamia Automation przez `DesktopRuntimeController`, który startuje zależności Core i Security przed workerem. Worker publikuje zdarzenia cyklu życia do ograniczonej tabeli `event_journal` w istniejącej bazie `astra.db`, więc historia jest objęta jej kopią SQLite. Security weryfikuje integralność łańcucha audytu przed startem automatyzacji. Zatrzymanie workera ma limit czasu; nieudane zatrzymanie pozostawia moduł w stanie `running` i blokuje zatrzymanie jego zależności. Lokalny endpoint `GET/HEAD /api/v1/runtime` udostępnia wyłącznie diagnostykę. To nadal nie jest globalny supervisor wszystkich procesów Astry.


## Diagnostyka desktopowa
Zakładka „Diagnostyka” korzysta z rzeczywistego stanu `DesktopRuntimeController`: pokazuje status modułów, włączenie, bezpieczne kody błędów oraz maksymalnie 20 ostatnich nazw zdarzeń i znaczników czasu. Nie renderuje payloadów ani treści zadań. Lokalny operator może jawnie uruchomić lub zatrzymać Core/Security/Automation. HTTP control plane pozostaje wyłącznie do odczytu.


## Lokalny snapshot Analytics
`business.analytics.LocalAnalytics` łączy jawnie wstrzyknięte lokalne magazyny CRM/produktów, projektów, księgi finansowej i skarbca. Raport nie zawiera nazw firm, kontaktów, opisów leadów ani treści projektów. Wartości szacunkowe CRM pozostają oddzielone od zaksięgowanych wpływów. Snapshot nie wykonuje transferów, nie wysyła danych i nie aktywuje modeli.


### Zbiorcze zamykanie runtime

`ModuleRuntime.stop_all()` wyznacza porządek zależności niezależnie od kolejności wpisów katalogu i zatrzymuje uruchomione moduły w odwrotnej kolejności topologicznej. Błąd jednego modułu nie blokuje próby zatrzymania niezależnych modułów. Zależność pozostaje uruchomiona, jeśli zależny moduł nie został bezpiecznie zatrzymany. Przy niepełnym zamknięciu metoda zgłasza pierwszy stabilny kod błędu zatrzymania; szczegółowe kody per moduł pozostają w `health()`. Desktop korzysta z tej samej ścieżki zamiast ręcznie utrzymywać kolejność nazw modułów.


### Agent run serialization and payload limits

`AgentManager` serializes execution to one in-flight task per manager instance. This protects the shared `BaseAgent` history used by the general agent and planner and prevents disabling a runner while it is active. Busy requests are rejected (not queued). The manager bounds task input to 256 KiB UTF-8 and result output to 1 MiB UTF-8. This does not implement multi-agent orchestration, persistence, or a wall-clock timeout.


### Durable local execution pause
The execution gate is persisted in the shared local SQLite database and checked before new `AgentEngine` tasks and scheduler batches are admitted. It is exposed in the CLI as `/execution-stop` and `/execution-resume` (exact `RESUME` confirmation). It is not a process terminator and does not interrupt work already running.


### Desktop execution-gate controls
The Diagnostics tab now displays the shared execution-gate state and provides operator-confirmed pause/resume actions. It uses the same durable SQLite flag as CLI and scheduler workers; active tasks are not forcibly interrupted.


### Specialist agents and orchestration
The seven specialist roles can be explicitly enabled when a remote model is already configured. Each uses the existing model instance and shared tool permissions/audit executor, with a role-specific system prompt and separate bounded conversation history. The orchestrator runs up to three unique ready roles sequentially; AI Gateway remains disabled by default and no additional model is introduced.


### Sandbox hardening
The sandbox now bounds and verifies ownership-marker files, rejects non-finite timestamps, serializes capacity/cleanup operations per manager instance, pins PATH to the platform's fixed default and restricts injected environment variables. Capacity is process-local, not a global cross-process quota. Linux bubblewrap/prlimit remains the only supported execution backend.


### Static-site release boundary
Static-site QA now rejects remote resource loads and form controls, allows only safe HTTPS navigation links or local anchors, and inspects a bounded regular file through a file descriptor. The generator still supports only a self-contained single HTML page; local image assets and interactive forms are not implemented.


### Automation retry lifecycle
Automation jobs now have a bounded attempt count, a dead-letter state and an explicit operator retry path. The delivery model remains at-least-once; handlers with external side effects must be idempotent.


### CRM data boundary
CRM creation and activity APIs reject control characters in displayed fields and event summaries, validate source URL authority/port syntax, and validate lead references before SQL operations. Import remains local-only; no outbound contact is performed.


### Finance aggregate bounds
Finance writes acquire an immediate SQLite write transaction before reading aggregate totals, enforcing a signed 64-bit ceiling independently for income and expense per currency across store instances. Treasury calculates net profit from two separately bounded sums. Existing over-limit legacy aggregates fail closed; no financial movement is performed.


### Order intake rate-limit boundary
The local order-intake API reuses the bounded sliding-window limiter: at most 4,096 client/scope buckets, expired-only reclamation and fail-closed rejection of new keys at capacity. The limiter is process-local and is not a distributed edge defense.


### Proposal lifecycle boundary

Proposal drafts can be retrieved by canonical UUID, read through a bounded no-follow regular-file reader (128 KiB maximum), listed in bounded pages (maximum 200 rows), and explicitly approved or rejected from the draft state using a conditional SQLite update. Repeated or stale decisions fail closed. Input validation rejects malformed lead references, control characters and non-ASCII currency codes. The CLI exposes paginated listing, safe artifact preview and an explicit typed confirmation. This records a local review decision only: it does not sign a contract, notify a customer, send an offer, create a payment, or move funds.


### Analytics KPI history

`business.analytics_history.AnalyticsHistoryStore` persists a strict whitelist of aggregate CRM, project, product, ledger and treasury values. It rejects inconsistent counts/balances/currencies, stores no names, contact details or descriptions, and prunes history to a configured maximum (default 365 rows). CLI capture is explicit (`/analytics`); `/analytics-history` lists stored records and `/analytics-trend` computes month-to-month aggregate deltas using the newest snapshot per month. History is local-only and does not transmit data.


Product Factory delivery archives can be checked locally with `BusinessPipeline.verify_delivery_package` or `/product-package-verify <id>`. Verification checks exact archive entries, bounded sizes, duplicate/path entries, CRC, manifest equality, approved artifact digest and a fresh static HTML QA pass. It never extracts files or publishes the package.
