# Astra AI — roadmapa „Miasto”

Roadmapa uzupełnia katalog źródłowy z `docs/MODULE_CATALOG.md`. Status katalogu jest nadrzędny; plan nie podnosi statusu modułu.

## Kolejność rozwoju
1. Wspólne kontrakty, uprawnienia, zdarzenia, diagnostyka i obsługa błędów.
2. Pamięć, agenci/narzędzia i fabryka produktów w trybie local-first.
3. CRM, finanse i automatyzacja z idempotencją oraz ręcznym zatwierdzaniem skutków zewnętrznych.
4. Analityka i infrastruktura: metryki, kopie zapasowe, odtwarzanie i kontrolowane aktualizacje.
5. Cloud/panel i integracje po weryfikacji prawnej, bezpieczeństwa i procesu danych.
6. BOS jako osobny, późniejszy etap na autoryzowanym, izolowanym stagingu.

## Kryteria ukończenia modułu
- Działający kod i jawny kontrakt; brak atrap i pustych przycisków.
- Uprawnienia, walidacja wejścia, limity zasobów, bezpieczne błędy i audyt.
- Testy jednostkowe, integracyjne, bezpieczeństwa, awarii, regresji i wydajności odpowiednie do ryzyka.
- Dokumentacja konfiguracji, ograniczeń, backup/restore i wyłączenia.
- Potwierdzony CI dla aktualnego commita oraz test PC, jeśli wymagany.

## Globalne bramki
- AI zdalne i wyłączone domyślnie; bez Ollama i lokalnego inference.
- Budżet aplikacyjny API maks. 30 PLN/miesiąc plus niezależny limit u providera.
- Stripe Live, transfery, płatności, zakupy, wdrożenia produkcyjne i wysyłka ofert wymagają osobnej zgody.
- Dane klientów dopiero po weryfikacji wymogów prawnych, prywatności, retencji i udziału rodzica/opiekuna.
- Jedna gałąź robocza `work/pc-first-no-model`; `master` pozostaje nietknięty.

## Znane luki globalne
- Katalog modułów jest opisowy, nie jest jeszcze globalnym wyłącznikiem wszystkich legacy entrypointów.
- Brakuje pełnego versioned API dla wszystkich domen, globalnego lifecycle modułów poza desktopowym Core/Security/Automation, pełnego browser E2E i automatycznego updatera/rollbacku.
- Cloud production E2E, pełny restore rehearsal i testy na fizycznym PC pozostają do wykonania.


## Aktualizacja: runtime modułów
Pierwszy jawny koordynator cyklu życia znajduje się w `core/module_runtime.py`. Obsługuje zależności, start/stop, rollback, ochronę aktywnych zależności i diagnostykę w obrębie jednego procesu. Pozostaje pamięciowy i nie obejmuje automatycznie legacy entrypointów. Desktopowy composition root integruje runtime z rzeczywistym workerem, bramką integralności audytu, dziennikiem zdarzeń i read-only endpointem `/api/v1/runtime`. Pozostaje rozszerzenie tego wzorca na kolejne rzeczywiste usługi oraz jawne kontrakty uprawnień dla operacji administracyjnych.

- Startup cleanup is best-effort and in-process; process-crash recovery and durable module-state reconciliation remain future work.


## Pięć bloków lokalnego domknięcia
- Product Factory: bezpieczny odczyt i aktualizacja metadanych projektów bez edycji ścieżki workspace.
- CRM: ścisła walidacja statusów i notatek bez cichego obcinania danych.
- Finance: walidacja kwot, walut, zakresów, kategorii i opisów księgowych.
- Automation: ścisłe parsowanie CSV.
- Analytics: lokalny snapshot zagregowanych danych domen bez ujawniania PII.


## Global execution admission control
The local execution gate now blocks admission of new agent tasks and scheduled work across processes sharing the same SQLite database. It defaults to enabled, fails closed on database errors, and can be paused/resumed from CLI. In-flight operations are not interrupted; process-wide cancellation and complete legacy-entrypoint coverage remain separate requirements.


## Sandbox remaining boundary
Sandbox metadata and environment validation are hardened, and manager capacity is serialized within one process. A global cross-process job quota, native Windows/macOS sandbox backend, and race-free descriptor-based cleanup against a malicious same-user process remain unimplemented; unsupported execution hosts must continue to fail closed.


## Product Factory static artifact boundary
Static-site QA is hardened against external resource fetches and unsafe file types, and reads are bounded. The generator remains a single-file HTML landing page; multi-file assets, local image uploads, form backends and production hosting remain separate work.


## CRM proposal workflow increment

The local proposal manager now supports canonical-ID lookup, bounded no-follow artifact reads, bounded newest-first pagination, and a single conditional decision from `draft` to `approved` or `rejected`. Decisions are terminal in this workflow, stale writes are rejected, and the CRM history event is committed in the same SQLite transaction. Input validation rejects malformed lead references, control characters and non-ASCII currency codes. The CLI exposes the bounded list, safe artifact preview and an explicit typed confirmation for local decisions. External delivery, signatures, contract lifecycle, and payment reconciliation remain explicitly out of scope.


## Persistent aggregate KPI history

Analytics now has an explicit local capture command and bounded SQLite history. Each snapshot stores only whitelisted aggregate values, validates count and ledger consistency, and prunes old rows according to configured retention. The `/analytics-trend` command computes month-to-month deltas from the newest snapshot per month. This closes the missing persistence layer and basic KPI trend calculation; profitability attribution and a full time-series dashboard remain future work.


## Product Factory handover verification

A local verifier now validates delivery ZIP contents and integrity against the QA-approved artifact, including strict entry allowlisting, bounded sizes, manifest equality, SHA-256, CRC and a fresh static QA run. This improves the handover boundary; multi-page applications, stores, full E2E browser validation and publishing remain out of scope.

## Automation Center operator lifecycle
The persistent scheduler now supports safe local inspection, pause/resume, interval changes and cancellation of paused, unleased jobs. These operations are guarded by canonical UUID validation and conditional SQLite writes. Multi-step workflow authoring, external notifications and durable idempotency keys for arbitrary side-effect handlers remain future work.

## Następny blok: wieloplikowe artefakty Product Factory

Kryterium wyjścia: ograniczony zestaw HTML/CSS/JS/lokalnych assetów; wspólne reguły ścieżek, rozszerzeń i limitów dla generatora oraz weryfikatora; brak rozpakowywania podczas weryfikacji; kompatybilność wsteczna; testy manipulacji ZIP, traversal, symlinków, duplikatów, limitów, hashy, CRC i referencji zewnętrznych. Do spełnienia całego kryterium status Fabryki Produktów pozostaje `partial`.
