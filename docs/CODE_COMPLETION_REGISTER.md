# Astra AI — rejestr kompletności kodu (baseline)

## Cel i reguły
Ten rejestr jest punktem startowym dla audytu wymagań kodowych. Nie jest sam w sobie wynikiem procentowym. Statusy pochodzą z `core/module_catalog.py`; nie wolno utożsamiać `ready_local` z odbiorem produkcyjnym. Każdy moduł trzeba rozbić na konkretne wymagania, kryteria akceptacji, testy i dowody na dokładnym SHA, zanim otrzyma wagę i status VERIFIED.

- **VERIFIED**: kod zintegrowany, testy odpowiednie do ryzyka przechodzą, bezpieczeństwo sprawdzone, CI dotyczy dokładnego SHA.
- **IMPLEMENTED**: kod istnieje, ale nie ma pełnych dowodów.
- **IN PROGRESS**: istnieją funkcje, ale są jawne braki.
- **BLOCKED BY TOOLING**: brak technicznego środowiska/narzędzia, nie czynność właściciela.
- **OWNER-BLOCKED**: wyłącznie ręczna decyzja/działanie właściciela; nie jest częścią autonomicznego mianownika kodowego.
- Wagi zostaną ustalone dopiero po dekompozycji na wymagania i ocenie zakresu/ryzyka; suma wag wymagań kodowych ma wynosić 100.
- Nie licz procentu z liczby plików, commitów, linii, testów ani samego statusu modułu.

## Snapshot modułów z katalogu
| Moduł | Status katalogu | Znane braki kodowe / weryfikacyjne |
|---|---|---|
| Astra Core | ready_local | Wersjonowane kontrakty wszystkich modułów; trwały rejestr stanu modułów; niezawodna dostawa zdarzeń |
| AI Gateway | disabled | Integracja E2E z dostawcą; provider-side spend cap; aktywacja pozostaje jawna i owner-gated |
| Memory | partial | Automatyczny zapis, centralna retencja, embeddings/inference pozostają wyłączone |
| Agents and tools | partial | Checkpointy kroków, idempotencja skutków zewnętrznych, modele i budżety per rola |
| Product Factory | partial | Dynamic backend/DB, integracje, browser E2E, responsywność |
| CRM | partial | Podpisy/akceptacja klienta i zewnętrzna synchronizacja; automatyczna komunikacja nie jest domyślnie dozwolona |
| Finance | partial | PayPal sandbox E2E, uzgadnianie opłat/zwrotów/sporów/wypłat; live money movement jest owner-gated |
| Infrastructure | partial | Monitoring Cloud, restore rehearsal i dostępność środowiska |
| Security Center | partial | Równoważny sandbox Windows/macOS, centralna reakcja, adversarial tests |
| Automation Center | partial | Edytor workflow, powiadomienia zewnętrzne, idempotencja handlerów |
| Analytics | partial | Atrybucja rentowności end-to-end, wykresy KPI w panelu |
| Astra Cloud and panel | partial | Backend E2E, browser E2E, prawna gotowość danych klientów |
| Installation | partial | Fizyczny PC acceptance, podpisany kanał aktualizacji i migracji |
| Knowledge and Developer Experience | partial | Coverage/matrix, drift docs-vs-code automation, uporządkowanie szkieletów |

## Wstępny rozkład gotowości
- 14 modułów: 1 `ready_local`, 12 `partial`, 1 `disabled`.
- Prosty indeks gotowości katalogu przy założeniu 1 punktu za ready, 0,5 za partial, 0 za disabled wynosi 50%. To wyłącznie wskaźnik orientacyjny katalogu, NIE procent ukończenia kodu, testów ani produktu.
- Brak jeszcze rozbitego, ważonego rejestru wymagań, więc dokładny autonomiczny procent kodu jest **nieustalony**.
- Historyczne 92,6% należy do wycofanego trackera 54 podetapów i nie może być używane jako bieżący wynik.

## Owner-gated — osobny mianownik
- Odbiór fizycznego PC właściciela.
- Dane firmy/operatora i decyzje legal/privacy.
- Sekrety i konta produkcyjne właściciela.
- Live payments, produkcyjne wdrożenie/release i publiczne przyjmowanie danych.
- Akceptacja ryzyka i decyzje biznesowe.

Nie włączaj tych czynności do autonomicznego procentu kodu. Nie oznaczaj ich jako wykonanych bez dowodu właściciela. Kod, testy sandbox i instrukcje przygotuj niezależnie.

## Następne kroki audytu
1. Rozbić każdy moduł na wymagania funkcjonalne i techniczne z identyfikatorami.
2. Przypisać zależności, ryzyko, kryteria akceptacji i testy.
3. Ustalić wagi przed oceną statusów.
4. Zweryfikować kod i testy na bieżącym SHA.
5. Oznaczyć VERIFIED wyłącznie na podstawie dowodów.
6. Zaktualizować procent oraz listę owner/tooling blockers.


## 2027-01-02 — Dowody CI i aktualny audyt

- Dokładny HEAD `dc78404195f5302304a2616a7cdc932741cefe45` ma PASS dla Astra tests, Windows installer i macOS compatibility zarówno push, jak i pull_request. CI run IDs: push `53207674558`, `53207674530`, `53207674613`; PR `53207677174`, `53207677075`, `53207677184`.
- Ten wynik potwierdza stan kodu na wskazanym SHA; nie potwierdza jeszcze wszystkich wymagań autonomicznej kompletności. Windows FileManager TOCTOU, brak równoważnego sandboxa Windows/macOS, brak pełnych E2E/adversarial/performance oraz owner-gated acceptance pozostają otwarte.
- Ważony rejestr wymagań nadal nie został rozbity na kryteria akceptacji z testami. Procent kompletności kodu pozostaje nieustalony; 50% indeksu katalogu modułów nie jest procentem ukończenia kodu.


## 2027-01-02 — Windows FileManager requirement status

- New implementation scope: Windows workspace directory pinning, reparse-point rejection, bounded no-follow reads, hard-link rejection, handle-anchored atomic writes and bounded listing.
- Source files: tools/windows_file_manager.py, tools/file_manager.py; regression coverage: tests/test_tools.py.
- Status: VERIFIED dla dokładnego SHA `67e1ff8559c606a726c4ecaae7d4306f8323e901`; Windows CI (push run `53229378365`, PR run `53229381956`) przeszedł, w tym pełny zestaw regresji FileManager.
- Remaining distinct gaps: Linux-only managed execution sandbox, no equivalent Windows/macOS OS isolation, and incomplete adversarial/E2E/performance coverage.


## 2027-01-02 — Windows atomic rename compatibility
- The first exact-SHA Windows test run found 19 failures from FileRenameInfo returning ERROR_INVALID_PARAMETER (87).
- The implementation uses RootDirectory=NULL plus an absolute extended target path, while retaining the pinned parent directory handle chain. Exact-SHA Windows CI passed after this correction.
- Status: VERIFIED dla SHA `67e1ff8559c606a726c4ecaae7d4306f8323e901`; 19 earlier FileRenameInfo failures were resolved and the new exact-SHA Windows CI passed.


## 2027-01-02 — Exact-SHA Windows FileManager verification

- Requirement VERIFIED at `67e1ff8559c606a726c4ecaae7d4306f8323e901` based on Windows installer workflow push `53229378365` and PR `53229381956`, both successful.
- The full Astra tests matrix also passed on push `53229378258` and PR `53229382100`; macOS compatibility passed on push `53229378360` and PR `53229382076`.
- This verifies the implemented Windows workspace file operations and regression tests on the CI Windows runners. It does not verify equivalent OS sandbox isolation on Windows/macOS or complete adversarial, browser E2E and performance coverage.


## 2027-01-02 — Zweryfikowane wymagania na exact SHA

| Wymaganie | Status | Dowód |
|---|---|---|
| EventBus: limit bajtowy payloadu przed materializacją z SQLite | VERIFIED | core/event_bus.py, regresja oversized payload; CI SHA c593b29afe93fa196160a5baa945ee5a3dbade19 |
| EventBus: bounded recovery scan do ostatnich history_limit rekordów | VERIFIED | regresja starego oversized rekordu poza retained history; dokładny CI SHA powyżej |
| PostgreSQL cloud backup/restore script roundtrip w izolowanej bazie | VERIFIED | backup, checksum, zmiana danych, restore i weryfikacja rekordu; cloud integration push 53288876429, PR 53288880115 |
| Restore: wrong database confirmation i tampered checksum fail-closed | VERIFIED | negatywne integracyjne próby bez zmiany rekordu docelowego; te same exact-SHA cloud runs |
| Zamykanie SQLite connection w teście EventBus | VERIFIED | closing(sqlite3.connect(...)); macOS/Windows/Ubuntu z ResourceWarning i PytestUnraisableExceptionWarning |
| Order intake performance smoke | VERIFIED | 100 zgłoszeń, limit 45 s i pamięć <64 MiB; macOS/Windows/Ubuntu exact-SHA CI |

- 6/6 workflow push/PR PASS dla SHA c593b29afe93fa196160a5baa945ee5a3dbade19.
- Powyższe VERIFIED dotyczy wyłącznie wymienionych wymagań, nie całych modułów ani całego produktu.


## 2027-01-02 — Ważony rejestr wymagań kodowych

- Dodano `docs/CODE_REQUIREMENTS.json` z 36 identyfikowalnymi wymaganiami, kryteriami akceptacji, testami i wagami sumującymi się do 100.
- Dodano `scripts/check_code_requirements.py`; waliduje ID, wagi, ścieżki testów oraz wymagane exact-SHA CI dla statusu VERIFIED.
- Baseline dowodowy: 41/100 punktów VERIFIED na SHA `6858d0d8295a148f9d086827b32da995ccf5e3d5`; pozostałe punkty są IMPLEMENTED lub IN_PROGRESS, nie są automatycznie uznawane za brak kodu.
- Walidator został dodany do Ubuntu/Windows i macOS CI; nowy kod walidatora wymaga testów na końcowym SHA przed uznaniem go za zweryfikowany.


## 2027-01-02 — Trwały kursor powiadomień zamówień

- Dodano keyset pagination po `(created_at, id)` w `OrderStore.list_after`; kolejność jest deterministyczna również przy identycznych timestampach.
- `OrderNotificationStore` utrwala kursor w tej samej transakcji co deduplikację, więc burst większy niż limit pojedynczego pollu jest opróżniany w kolejnych pollach bez pomijania zamówień.
- Pierwszy poll nadal seeduje historyczny ogon bez wysyłania starych powiadomień. Limit i pamięć pozostają ograniczone.
- Dodano regresje dla 505 nowych zamówień, remisu timestampów i niezgodnego adaptera.
- Status: IMPLEMENTED; wymaga exact-SHA CI przed VERIFIED.
