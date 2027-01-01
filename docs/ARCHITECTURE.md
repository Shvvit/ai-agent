# Astra City — architektura systemu

## Założenia i granice

Astra jest projektem local-first/PC-first. Dane operacyjne na komputerze są przechowywane lokalnie, a zdalne wnioskowanie modelu jest opcjonalne i domyślnie wyłączone. Repozytorium i pakiet aplikacji nadal używają nazwy Astra AI. System składa się z kilku niezależnych punktów wejścia, wspólnego rdzenia, lokalnych magazynów danych oraz opcjonalnego profilu chmurowego.

## Warstwy i główne moduły

1. **Interfejsy**
   - CLI: `apps/cli/main.py`, instalowane polecenie `astra`.
   - Desktop: `apps/desktop/main.py`, instalowane polecenie `astra-desktop`; aplikacja desktopowa korzysta ze wspólnego katalogu danych użytkownika.
   - Lokalny storefront i API: `apps/web/`, `web/`, `api/server.py`; serwer developerski nasłuchuje wyłącznie na loopback.
   - Astra Cloud: `api/cloud_server.py`, `api/cloud.py`, panel i konfigurator webowy; to osobny, opcjonalny profil wdrożeniowy, nie aktywny backend produkcyjny.

2. **Rdzeń**
   - `core/engine.py`, `core/task_manager.py`, `core/paths.py`, `core/health.py` i katalog modułów.
   - Obsługa zadań, diagnostyka, polityki, błędy, ścieżki danych i odzyskiwanie stanu.

3. **Agenci i AI Gateway**
   - `agents/base.py`, `agents/manager.py`, `agents/planner.py`, `agents/orchestrator.py`, `agents/run_store.py`.
   - `AgentRunStore` zapisuje lokalną historię orkiestracji w istniejącej bazie SQLite; CLI udostępnia listę i bezpieczne ponowienie dla specjalistów bez narzędzi workspace.
   - Rejestr narzędzi w `tools/registry.py`; wykonanie i kontrola uprawnień w `tools/tool_executor.py`.
   - `models/client.py` jest klientem zdalnego API zgodnego z OpenAI. AI wymaga jawnego `AI_ENABLED=true`, konfiguracji modelu, sekretu i cen tokenów. Nie ma domyślnego lokalnego inference.
   - Specjaliści mogą pracować sekwencyjnie albo równolegle (maksymalnie trzy niezależne instancje bez narzędzi workspace). Współdzielą skonfigurowany model i budżet; nie otrzymują rekurencyjnej delegacji.

4. **Domena biznesowa**
   - `business/pipeline.py`: cykl produktu, QA, CRM, leady, zadania i aktywności.
   - `business/quality.py`: deterministyczna kontrola statycznego HTML.
   - `business/delivery_manifest.py` i `business/delivery_zip.py`: ograniczone manifesty i paczki ZIP.
   - `business/proposals.py`, `business/sales.py`, `business/analytics.py`, `business/treasury.py`: szkice ofert, raporty i lokalne planowanie finansowe.
   - `api/paypal_gateway.py`: opcjonalny adapter PayPal Sandbox (OAuth, Orders v2, oficjalna weryfikacja webhooków); Live pozostaje zablokowany domyślnie.

5. **Automatyzacja i dane**
   - `automation/scheduler.py` oraz zarejestrowane handlery: lokalny harmonogram SQLite, dzierżawy, retry i dead-letter.
   - `storage/`: lokalne magazyny, kopie zapasowe i odtwarzanie.
   - `memory/`: pamięć sesji i pamięć projektowa.
   - `models/budget.py`: lokalna rezerwacja i rozliczanie szacowanego kosztu modelu.

6. **Bezpieczeństwo**
   - `security/`: zgody jednorazowe, polityki narzędzi, sekrety i dziennik audytowy.
   - `tools/path_security.py`, `tools/file_manager.py`, `tools/managed_executor.py`: ograniczenia dostępu do workspace i wykonania.
   - Kontrolowane wykonanie Pythona jest dostępne wyłącznie na wspieranym Linux z wymaganymi narzędziami izolacji; na Windows/macOS system odmawia wykonania zamiast przechodzić do zwykłego subprocess.

## Punkty wejścia i profile uruchomienia

| Profil | Wejście | Dane | Granica |
|---|---|---|---|
| CLI/desktop lokalny | `astra`, `astra-desktop` | lokalne SQLite i workspace | praca na koncie systemowym użytkownika |
| Lokalny intake | `astra-api` / `python -m api.server` | lokalna baza zamówień i prywatne pliki | loopback only; nie jest serwerem publicznym |
| Worker lokalny | `astra-worker` | wspólna baza harmonogramu | wykonuje tylko jawnie zarejestrowane handlery |
| Astra Cloud | `astra-cloud` | PostgreSQL przez TLS | osobna konfiguracja, uwierzytelnianie i kontrola originu; nie wdrożono produkcyjnie |

## Przepływ produktu i dostawy

1. Utworzenie produktu w lokalnym pipeline.
2. Przejście stanów produktu i zbudowanie statycznego artefaktu HTML.
3. Deterministyczne QA oraz zapis SHA-256 zatwierdzonego artefaktu.
4. Ponowna walidacja artefaktu przed eksportem.
5. Zebranie assets z katalogu produktu z ochroną symlinków, typów plików, liczby plików i rozmiarów.
6. Zbudowanie manifestu oraz ZIP v1/v2.
7. Weryfikacja integralności ZIP i manifestu przed ręcznym przekazaniem.
8. Publikacja, wysyłka i akceptacja klienta pozostają odrębnymi, ręcznie zatwierdzanymi czynnościami.

Product Factory obecnie celuje w statyczne strony/landing pages. Nie jest pełnym generatorem aplikacji, sklepów ani arbitralnych backendów.

## Magazyny danych

- Lokalny stan operacyjny, CRM, projekty, budżet i harmonogram są przechowywane w SQLite w katalogu danych użytkownika.
- Workspace produktów i plików jest oddzielony od publicznego katalogu statycznego.
- Astra Cloud korzysta z PostgreSQL i nie może polegać na ulotnym systemie plików hostingu do przechowywania danych klientów.
- Klucze API i connection stringi są przekazywane przez zmienne środowiskowe/sekrety; nie należą do repozytorium ani eksportów produktów.
- Lokalna księga finansowa i podział zysku są ewidencją, a nie rachunkiem bankowym, portfelem lub mechanizmem transferu pieniędzy.

## Główne granice zaufania

- Treść użytkownika, brief klienta, pliki i odpowiedzi modelu są danymi niezaufanymi.
- Narzędzia modelu są ograniczone do jawnego rejestru i walidowanych schematów; `run_python` nie jest narzędziem modelu.
- Ścieżki są ograniczane do workspace; odczyty/eksporty mają limity rozmiaru i odrzucają symlinki oraz pliki specjalne.
- Lokalny API order-intake nie udostępnia publicznego odczytu zamówień i blokuje bindy publiczne.
- Cloud rejestracja publiczna pozostaje domyślnie wyłączona. Przed prawdziwymi danymi klientów wymagane są dokumenty prywatności/retencji, procedury, backup/restore, monitoring i przegląd prawny.
- CRM nie wysyła automatycznie ofert ani wiadomości. Stripe nie jest połączony; płatności live nie są aktywne.
- Specjaliści równolegli są beznarzędziowi i ograniczeni do trzech; tryb równoległy nie oznacza równoległego wykonywania kodu na komputerze.

## CI, instalacja i weryfikacja

GitHub Actions sprawdza testy na Linux/Windows dla Python 3.12 i 3.13, osobną macOS macierz oraz budowanie i smoke test instalatora Windows. Testy statyczne stron demo weryfikują również, czy lokalne odnośniki do plików i kotwic prowadzą do istniejących zasobów wewnątrz katalogu `web/`. Zielone CI nie zastępuje testu akceptacyjnego na fizycznym komputerze użytkownika, przeglądarkowego E2E, wdrożenia produkcyjnego ani przeglądu prawnego.

## Znane ograniczenia architektury

- AI Gateway jest wyłączony domyślnie; nie potwierdzono integracji live z kontem dostawcy.
- Brak pełnego generatora aplikacji/sklepów i pełnych testów przeglądarkowych.
- Brak równoważnego sandboxa OS dla Windows/macOS.
- Cloud nie jest wdrożony i nie jest gotowy do przyjmowania prawdziwych danych klientów.
- Brak podpisanego kanału aktualizacji i pełnej migracji danych.
- Brak trwałego rejestru stanu delegacji agentów i niezależnych modeli/budżetów per rola.

---

## Product Factory v2 — builder, pipeline i CLI

- `business.delivery_zip` buduje deterministyczne archiwa ZIP schema v2 z manifestem, stałymi metadanymi i limitami rozmiaru.
- Weryfikacja działa in-memory, bez ekstrakcji do workspace; kontroluje allowlistę wpisów, duplikaty nazw, szyfrowanie, typy plików, metody kompresji, rozmiary, współczynnik kompresji, SHA-256 i CRC.
- `BusinessPipeline.create_delivery_package_v2` integruje builder z cyklem produktu. Wymaga stanu po QA, ponownie sprawdza artefakt i automatycznie zbiera ograniczone zasoby z `products/<id>/assets/`.
- `BusinessPipeline.verify_delivery_package_v2` weryfikuje istniejącą paczkę bez jej rozpakowywania.
- CLI udostępnia `/product-package-v2` oraz `/product-package-v2-verify`. API i format v1 pozostają dostępne osobno dla kompatybilności wstecznej.
- Paczka pozostaje lokalnym artefaktem. Nie jest wysyłana, publikowana ani wdrażana automatycznie.


### Granice nazw manifestu w ZIP v2
Główny wpis `manifest.json` jest zarezerwowany bez względu na wielkość liter. Zagnieżdżony zasób, np. `assets/MANIFEST.JSON`, jest odrębną ścieżką i może być pakowany; test integracyjny potwierdza jego zachowanie i poprawną weryfikację archiwum.

### ZIP v2 — semantyka pustych i zagnieżdżonych assets
Pusty katalog `products/<id>/assets/` nie dodaje wpisów do archiwum; paczka nadal zawiera zatwierdzony `index.html` i manifest. Zagnieżdżone pliki są pakowane pod ścieżką względną względem katalogu produktu (np. `assets/css/site.css`) bez spłaszczania nazw.


### Bezpieczny podgląd assets produktu
`BusinessPipeline.list_product_assets` udostępnia posortowane metadane plików w `products/<id>/assets/` (ścieżka względna, rozmiar i SHA-256), bez wykonywania ani ujawniania treści. Operacja sprawdza UUID i istnienie produktu, odrzuca symlinki oraz pliki specjalne i stosuje limity 128 plików, 2 MiB na plik, 8 MiB łącznie, 512 katalogów, 640 wpisów katalogowych i głębokość drzewa maksymalnie 16. CLI udostępnia `/product-assets <id>`.


### Snapshot zasobów podczas budowania ZIP v2
Builder pipeline odczytuje ograniczone pliki assets do pamięci, a następnie tworzy archiwum z przechwyconych bajtów. Zmiana pliku źródłowego po tym odczycie nie modyfikuje zawartości bieżącej paczki; test regresji sprawdza ten kontrakt i końcową weryfikację manifestu.


### Granice automatycznego zbierania assets
Pipeline przechwytuje zawartość zwykłych plików do ograniczonego snapshotu przed budową ZIP v2. Testy graniczne obejmują 2 MiB na plik, 8 MiB łącznie (razem z zatwierdzonym HTML), 128 plików, zagnieżdżone symlinki, kolizje ścieżek ignorujące wielkość liter i pliki specjalne. Weryfikacja archiwum pozostaje in-memory i nie rozpakowuje danych do workspace.


### Kolizje nazw automatycznie zbieranych assets
Pipeline ZIP v2 oraz podgląd assets odrzucają ścieżki względne, których postać po `casefold()` jest identyczna. Zapobiega to niejednoznacznym paczkom na systemach plików i platformach o różnej semantyce wielkości liter. Gdy system plików sam nie pozwala utworzyć dwóch takich nazw, test platformowy pomija wyłącznie ten niemożliwy scenariusz.


## Ograniczona równoległa orkiestracja agentów

- `AgentManager.run_parallel` wykonuje maksymalnie trzy różne role specjalistyczne w osobnych wątkach i zwraca wyniki w kolejności wejściowej.
- Równolegle mogą działać wyłącznie niezależne instancje `BaseAgent` z pustym rejestrem narzędzi. Role `general` i `planner`, współdzielone instancje i agenci z narzędziami są odrzucani przed uruchomieniem.
- Każda rola zachowuje własną historię rozmowy; model i budżet dostawcy są współdzielone. Wymagany jest aktywny AI Gateway, który pozostaje wyłączony domyślnie.
- `AgentOrchestrator.run` zachowuje tryb sekwencyjny. `run_parallel` udostępnia tryb równoległy, a CLI ma osobną komendę `/orchestrate-parallel`.
- Zadanie ma limit 256 KiB, każda odpowiedź 1 MiB, liczba ról wynosi 1–3, a łączny wynik jest ograniczony. Błędy dostawcy są zamieniane na stabilny kod błędu bez ujawniania treści odpowiedzi.


### Granica bezpieczeństwa równoległych specjalistów

Równoległy manager dopuszcza wyłącznie dokładne instancje `BaseAgent` z dokładnym typem `ToolExecutor`, dokładnym typem `ToolRegistry` i pustym zestawem definicji. To celowo odrzuca podklasy mogące nadpisać dispatch narzędzi. Specjaliści nadal współdzielą skonfigurowany obiekt modelu/budżetu, ale mają osobne historie i nie otrzymują żadnych definicji narzędzi.


## Normalizacja nazw artefaktów
Manifesty Product Factory i verifier ZIP v2 odrzucają kolizje pełnych ścieżek po normalizacji Unicode NFC oraz casefold. Ta sama reguła obowiązuje przy tworzeniu i odtwarzaniu archiwów kopii zapasowych, aby wynik był przenośny pomiędzy systemami plików.


## Cloud authentication throttling
Cloud login/registration uses a bounded process-local sliding-window limiter (10 attempts per identity/IP key over 15 minutes, maximum 4,096 active keys). Capacity exhaustion fails closed for new keys instead of evicting active counters. This is not a distributed limiter; public multi-instance hosting requires a trusted shared edge control.


## Cloud login throttling
Cloud authentication enforces independent sliding-window budgets per normalized account (10 attempts/15 minutes) and source IP (30 attempts/15 minutes), each bounded to 4,096 active keys. Capacity exhaustion rejects new keys instead of evicting active counters. The implementation is process-local; multi-instance deployments need a trusted shared edge limiter. Source IP comes from the WSGI server's `REMOTE_ADDR`, not untrusted forwarded headers.


### Cloud authentication limiter allocation
The source-IP sliding window is checked before the per-account limiter. Requests rejected by the IP budget do not allocate account buckets, preventing a blocked source from exhausting the bounded account-key map by rotating identifiers. Both limiters remain process-local and fail closed at capacity.


### Static Product Factory HTML request surface
Static release QA rejects URL-bearing `background`, `ping`, and `attributionsrc` attributes in addition to the existing external-resource and form-action checks. Only validated HTTPS anchor navigation and local fragment anchors are permitted.


### Backup restore input handling
Directory restore accepts only regular archive files, uses a checked non-blocking file descriptor, compares source identity metadata and enforces a separate compressed-archive size cap before extraction. It rejects a source archive located inside the target directory being replaced.


### Backup restore verification
The regular-file input guard, checked descriptor, compressed ZIP size cap and target-contained archive rejection passed 56 backup tests and the full 1,024-test suite (9 PostgreSQL tests skipped locally). Required Linux/Windows/macOS and installer CI passed for commit `f0493c08d2a06cc2718592a8270bc996ed414123`.


### Reference image bounds
Order intake inspects PNG IHDR, JPEG SOF and WebP VP8X/VP8/VP8L dimensions before accepting a reference image. All accepted formats share a 10,000-pixel per-side and 20-million-pixel total bound.


### Order intake image dimension verification
PNG/JPEG/WebP dimension bounds (10,000 px per side, 20 million total pixels) passed the exact-source 1,033-test suite and all required Linux/Windows/macOS push/PR workflows for `fcb4508c474c188ef50ee5a96cf4298bfe3ab515`.


## Product Factory asset traversal — POSIX descriptor boundary
On POSIX systems supporting descriptor-relative operations, the asset collector opens the workspace/product/assets directory chain without following symlinks, pins each directory descriptor during traversal, verifies directory identity after open, and opens/reads files relative to the pinned parent descriptor. Asset content is captured from the verified descriptor and passed to the ZIP builder or metadata hasher without a second path lookup. Windows uses a separate pinned-handle implementation for Product Factory asset traversal and the general workspace FileManager; reparse points are rejected and parent directory handles deny delete-sharing. General FileManager writes use handle-anchored atomic replacement. Windows-specific race regressions are required in the exact-SHA CI. Newly opened handles/descriptors are closed on failed identity checks or metadata errors.


## Proposal decisions and scope revisions

`ProposalManager` stores local proposal decisions in `proposal_decisions` and scope revision links in `proposal_revisions`.

- `update_status` accepts only `approved` or `rejected` from `draft` and requires the exact confirmation token (`APPROVE` or `REJECT`). It writes the status, actor, proposal snapshot SHA-256, scope/deliverables SHA-256 and CRM lead event in one SQLite transaction.
- SQLite triggers make decision and revision rows append-only (UPDATE/DELETE are rejected). `verify_decision` recomputes hashes and checks the proposal status/lead binding.
- `create_revision` accepts only a verified approved parent and creates a new draft linked to the prior proposal with a bounded change summary and prior snapshot hash. The approved proposal is not overwritten.
- CLI: `/proposal-decide`, `/proposal-revise`, `/proposal-history`.

This is a local owner-review/audit record, not a customer signature, proof of external customer acceptance, contract, or legal e-signature. Sending offers remains a separate manual action.


## Windows asset traversal race boundary

The Windows asset collector enumerates directories from pinned handles opened without `FILE_SHARE_DELETE`. A Windows-only deterministic test attempts to rename a nested directory while its handle is live; the rename is rejected and the original file remains readable. This verifies the specific directory-rename race boundary on Windows Python 3.12/3.13. It does not replace the remaining ZIP extraction, authentication/session adversarial tests or manual PC acceptance.


## Persistent specialist orchestration — active-run admission

The local SQLite run store serializes new-run admission with BEGIN IMMEDIATE and rejects creation once 16 orchestration runs are already active. This global database-level bound applies across local processes, not just one AgentManager instance. Failed and completed runs release their active slot; terminal-run retention remains separately capped. This prevents multiple local processes from growing the active run queue without limit. Expired or missing leases are marked failed during new-run admission, preserving resumability while releasing stale capacity. Resume admission uses the same serialized active-run bound, so retries cannot bypass the limit.


## Cloud order status transitions

Administrative order status changes are serialized with a row lock and follow the same guarded progression as the local CRM: new → reviewed → proposal → won, with lost available from each open state. Repeating the current status is idempotent; terminal won/lost states cannot be reopened through the ordinary status endpoint. Payment settlement remains a separate verified webhook path.

### Publiczny intake i rate limiting

Publiczny endpoint `/api/cloud/public-leads` korzysta z osobnego, ograniczonego pamięciowo limitera 10 żądań na 15 minut na `REMOTE_ADDR`. Nie używa wspólnego syntetycznego identyfikatora konta, aby aktywność jednego odwiedzającego nie blokowała wszystkich pozostałych. Limiter logowania pozostaje niezależny i nadal łączy budżet adresu IP z budżetem konta. Nie ufamy nagłówkom `X-Forwarded-For` na poziomie aplikacji; adres źródłowy musi być ustawiony przez zaufany serwer WSGI/proxy.

Adres `REMOTE_ADDR` jest parsowany jako literał IPv4/IPv6 i kanonikalizowany przed hashowaniem, dzięki czemu równoważne zapisy IPv6 używają tego samego kubełka. Brakujący lub niepoprawny adres trafia do wspólnego kubełka `unknown`. Limiter jest w pamięci procesu i nie zapewnia globalnego budżetu przy wielu workerach/instancjach; wdrożenie wieloinstancyjne wymaga wspólnego limitera na zaufanym edge. Aplikacja nie ufa nagłówkom `X-Forwarded-For`.


### Cloud session token input validation
Session cookies and CSRF headers must match the exact 43-character unpadded base64url representation of 32 random bytes. Invalid cookie values are rejected before database access; malformed CSRF values become ordinary permission failures (403), not internal errors. Session tokens remain HttpOnly, SameSite=Lax, and Secure in the hosted configuration.


### Cloud peer IP canonicalization
Login, registration, and public lead throttles derive their source identity only from WSGI REMOTE_ADDR. IPv4 and IPv6 literals are canonicalized; IPv4-mapped IPv6 addresses share the native IPv4 bucket. Missing or malformed peer values share a fail-closed fallback bucket. Forwarded headers are deliberately ignored unless a separately trusted edge is configured outside this application.


### Static HTML quality tests
Regresje publicznych celów nawigacyjnych w `tests/test_quality.py` są parametryzowane przez `pytest`; moduł testowy importuje framework jawnie. Walidator produkcyjny pozostaje niezależny od frameworka testowego. CI dokładnego SHA jest wymagane przed uznaniem bloku za odebrany.


### Owner acceptance and disaster-recovery evidence

Operational acceptance is tracked in [OWNER_ACCEPTANCE.md](OWNER_ACCEPTANCE.md). It distinguishes CI verification from real-device acceptance and requires recovery rehearsal against a separate test database. SQLite restore must not run while Astra processes or sidecar files are active. PostgreSQL restore is destructive and must be restricted to a separate non-production database with an exact database-name confirmation. No OS-level sandbox is claimed for Windows/macOS; unsupported hosts fail closed. These controls are prerequisites, not proof of production readiness.


## Astra Cloud — authenticated order message threads

Cloud order conversations are stored in the tenant-scoped PostgreSQL `cloud_messages` table. The API exposes authenticated `GET` and CSRF-protected `POST /api/cloud/orders/{order_id}/messages` operations. GET reads are limited to 120 requests per authenticated user per minute through the shared Cloud rate limiter. Access is derived from the parent order: customers can only access their own order in their tenant; admin access follows the Cloud administrator policy. Message bodies are trimmed, limited to 1–4,000 characters, and reject NUL bytes. Reads are bounded to the newest 100 messages and returned in chronological order using the `cloud_messages_thread_idx` index on `(order_id, created_at DESC, id DESC)`; the API currently has no pagination. The PC desktop client validates UUID order IDs, uses the authenticated session cookie and CSRF token, and displays/sends messages only after explicit operator interaction. The browser customer panel uses the same authenticated session and CSRF-protected POST endpoint, renders message content with text nodes, and requires explicit form submission. No automatic outreach or background message sending is performed. Push/email notifications remain unimplemented.


## Treasury test fixture dates
Treasury tests derive their reporting month from the current UTC month because `FinanceStore.add_entry()` timestamps entries at insertion time in UTC. Hard-coded historical months made valid entries fall outside the queried period after the calendar advanced, causing false failures across Linux, Windows and macOS. Production ledger and treasury semantics are unchanged; tests remain deterministic within a run because all fixture entries are inserted in the same current month. The full cross-platform CI for the correction is required before acceptance.


## Windows workspace FileManager

The general workspace FileManager uses WindowsWorkspaceAccess on Windows instead of the previous path-based fallback. It pins the directory chain with native handles, validates final paths and reparse attributes, opens leaf files without write/delete sharing, and performs atomic writes with a handle-anchored FileRenameInfo operation. The workspace path guard remains a pre-validation layer; it is not the race-safety mechanism. This implementation does not enable untrusted code execution on Windows.
