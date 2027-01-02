## 2027-01-02 — Stabilize EventBus concurrency test deadline
- Windows CI exposed a 3-second thread-join timeout under concurrent workflow load (1427 passed, 1 failed, 50 skipped). Kept all assertions and changed the test to a single 10-second monotonic deadline with an explicit stuck-thread diagnostic.

## 2027-01-02 — Windows process-close ABI and security documentation
- Explicitly declared EnumWindows callback and LPARAM types for 64-bit-safe ctypes dispatch.
- Removed the stale security overview that said Windows process termination was entirely blocked; it now documents graceful WM_CLOSE and no-force-kill limitations.

## 2027-01-02 — Windows graceful process-close support
- Added a Windows WM_CLOSE path bound to process-handle creation-time checks and a bounded SendMessageTimeoutW. The feature remains fail-closed for processes without verified top-level windows and never escalates to forced termination.
- Added regressions for approval, safe no-window behavior and native API error sanitization. Awaiting exact-SHA Windows/macOS/Linux CI.

## 2027-01-02 — Exact-SHA checkpoint: EventBus, restore drill and cross-platform CI

- Zweryfikowany HEAD: c593b29afe93fa196160a5baa945ee5a3dbade19 na work/pc-first-no-model; PR #4 otwarty i niescalony.
- Dokładny CI dla tego SHA: Astra tests push 53288876429 PASS i PR 53288880115 PASS; macOS compatibility push 53288876417 PASS i PR 53288880106 PASS; Windows installer push 53288876409 PASS i PR 53288880070 PASS. Łącznie 6/6 workflow PASS.
- Astra tests: Ubuntu Python 3.12/3.13 — po 1444 passed, 32 skipped; Windows Python 3.12/3.13 — po 1426 passed, 50 skipped. macOS Python 3.12/3.13 — po 1439 passed, 37 skipped. Brak błędów; filtry ResourceWarning i PytestUnraisableExceptionWarning aktywne.
- Cloud integration: PostgreSQL messaging 3 passed; tenancy/admin 19 passed; rzeczywisty backup → zmiana rekordu → restore 1 passed. Test odrzuca złą nazwę bazy i podrobiony checksum bez modyfikacji celu; poprawny restore przywraca oryginalny rekord. Używa klienta PostgreSQL 16 zgodnego z serwerem i wyłącznie tymczasowej bazy CI.
- EventBus: SQLite sprawdza długość payloadu po stronie bazy przed materializacją; kontrola obejmuje tylko ostatnie history_limit rekordów. Regresje dla oversized payloadu i starego rekordu poza retained history przeszły na dokładnym SHA. Wymaganie jest VERIFIED.
- Zlikwidowano niezamknięte połączenie SQLite w teście EventBus; ścisłe ostrzeżenia nie wykryły dalszych wycieków na Ubuntu, Windows ani macOS.
- Cross-platform order-intake smoke test: limit czasu 45 s (poprzedni 20 s był niestabilny na Windows CI; zmierzono 24,56 s), limit pamięci nadal <64 MiB.
- Package smoke tests: wheel install, CLI startup, worker entry point i uninstall PASS; customer-ready demo package PASS; dependency audit: brak znanych podatności. Windows installer build PASS.
- Ten checkpoint nie oznacza 100% całego projektu. Nierozwiązane pozostają m.in. równoważny sandbox OS Windows/macOS, pełne browser E2E/adversarial, trwała dostawa zdarzeń, pełny workflow/notifications, per-role budgets/idempotency, owner restore rehearsal/RPO/RTO, legal/privacy i odbiór na PC właściciela.
- Nie wykonano merge, deploy, release, transakcji, aktywacji płatnych usług ani kontaktu z klientami.

## 2027-01-02 — Stabilizacja cross-platform performance smoke testu
- Zwiększono limit czasu dla 100 izolowanych zgłoszeń order-intake z 20 do 45 sekund. Windows CI pod obciążeniem równoległych workflow zmierzył 24,56 s, więc poprzedni próg był zbyt ciasny i niestabilny.
- Test nadal ogranicza pamięć szczytową do 64 MiB i zachowuje limit czasu 45 s jako szeroki regresyjny smoke gate, nie benchmark.

## 2027-01-02 — Pełne wykrywanie niezamkniętych zasobów we wszystkich platformach CI
- MacOS potwierdził poprawkę testu SQLite bez ostrzeżeń przy filtrze `PytestUnraisableExceptionWarning`.
- Rozszerzono ten sam filtr na Ubuntu, Windows, Cloud integration i Windows installer, aby wyjątki podczas finalizacji obiektów/połączeń nie pozostały jedynie ostrzeżeniem.
- Zmiana oczekuje na exact-SHA CI.

## 2027-01-02 — Dopasowanie klienta PostgreSQL w restore drill
- Pierwszy test wykazał, że najnowszy klient pg_restore emitował `SET transaction_timeout`, którego nie obsługuje serwer PostgreSQL 16 używany w CI.
- Zmieniono test na uruchamianie `pg_dump` i `pg_restore` z obrazu `postgres:16`, tego samego major version co serwer. Katalog `/tmp` jest współdzielony, a kontener działa z UID/GID runnera, aby zachować prawa plików backupu.
- Usunięto instalację niezgodnego klienta hostowego. Wymaga ponownego CI.

## 2027-01-02 — Negatywne testy bezpieczeństwa PostgreSQL restore
- Integracyjny restore drill sprawdza teraz również odmowę dla błędnej nazwy docelowej i zmodyfikowanego checksum SHA-256.
- Po obu odrzuconych próbach test potwierdza, że zawartość bazy pozostała niezmieniona; dopiero poprawny checksum i jawna nazwa celu przywracają backup.

## 2027-01-02 — Ograniczony skan dziennika zdarzeń
- Kontrola rozmiaru uszkodzonych payloadów obejmuje wyłącznie ostatnie rekordy, które EventBus faktycznie odtwarza zgodnie z `history_limit`.
- Zapobiega to niepotrzebnemu skanowaniu całej starej bazy i odrzucaniu uruchomienia z powodu danych poza zachowywaną historią; nadal odrzucane są oversized rekordy z aktywnego okna odtwarzania.
- Dodano regresję dla starego oversized rekordu poza zachowywaną historią.

## 2027-01-02 — Izolowany PostgreSQL backup/restore roundtrip w CI
- Dodano integracyjny test uruchamiający rzeczywiste `cloud-backup.sh` i `cloud-restore.sh` na tymczasowej bazie PostgreSQL CI.
- Test weryfikuje dump custom-format, checksum SHA-256, jawne potwierdzenie nazwy bazy i odtworzenie rekordu po kontrolowanej zmianie.
- Baza testowa jest tworzona i usuwana w bloku `finally`; test nie dotyka żadnego środowiska produkcyjnego.
- Dokładny CI nowego SHA jest wymagany przed statusem VERIFIED.

## 2027-01-02 — CI: ResourceWarning jako błąd regresyjny
- Główna macierz Astra, testy Cloud messaging, macOS i Windows installer uruchamiają pytest z `-W error::ResourceWarning`.
- Otwarty zasób (np. niezamknięte połączenie SQLite lub plik) powoduje teraz błąd CI zamiast pozostać niezauważonym ostrzeżeniem.
- Zmiana workflow oczekuje na dokładne CI dla nowego SHA.

## 2027-01-02 — Ochrona odtwarzania dziennika zdarzeń przed oversized payload
- EventBus sprawdza długość bajtową payloadów w SQLite przed pobraniem ich do pamięci Pythona.
- Zbyt duży lub zmodyfikowany rekord powoduje fail-closed podczas startu; dodano regresję dla rekordu przekraczającego limit skonfigurowany w EventBus.

## 2027-01-02 — Weryfikacja Windows FileManager na dokładnym SHA

- Aktualny checkpoint: `67e1ff8559c606a726c4ecaae7d4306f8323e901` na `work/pc-first-no-model`.
- GitHub Actions dla dokładnego SHA: Astra tests push `53229378258` i PR `53229382100`; Windows installer push `53229378365` i PR `53229381956`; macOS compatibility push `53229378360` i PR `53229382076`. Wszystkie 6 workflow zakończyły się PASS.
- Astra tests potwierdziły macierz Ubuntu/Windows Python 3.12/3.13, integrację PostgreSQL/Cloud, smoke test paczki demo oraz audyt zależności. Windows installer potwierdził build i smoke test instalatora, uruchomienia i bezpiecznej deinstalacji. macOS potwierdził testy Python 3.12/3.13.
- Windows FileManager: testy regresyjne przypiętych katalogów, reparse points, hardlinków i atomowego rename są teraz potwierdzone przez dokładny Windows CI. Status tego konkretnego wymagania podniesiono z IMPLEMENTED do VERIFIED dla SHA powyżej.
- Ten wynik nie potwierdza pełnej izolacji niezaufanego kodu na Windows/macOS, pełnych testów adversarial/E2E/performance ani gotowości produkcyjnej.
- Nie wykonano merge, deploy, release, aktywacji płatności ani kontaktu z klientami. PR #4 pozostaje otwarty i niescalony; `master` bez zmian.

## 2027-01-01 — Naprawa testów skarbca po zmianie miesiąca UTC
- CI dla HEAD `7b03de2d4b41b7e4205102894bc537a1fe3a0f5e` wykazało 5 błędów w `tests/test_treasury.py` na Linux, Windows i macOS: testy dodawały wpisy z bieżącym `occurred_at`, ale odczytywały sztywno miesiąc `2026-12`. Po przejściu na styczeń 2027 księga prawidłowo zwracała 0 dla grudnia; błędne były fixture testowe.
- Zmieniono testy, aby używały bieżącego miesiąca UTC (`_CURRENT_MONTH`), zgodnego z timestampem generowanym przez `FinanceStore.add_entry()`. Produkcyjny kod księgi i skarbca nie został zmieniony.
- Commit testów: `ee1088041fdf3dc4b8f2f21884315e5d2dc50c00`. Dokumentacja architektury i katalogu modułów wyjaśnia teraz tę granicę czasu.
- Weryfikacja CI dla końcowego SHA tej serii jest wymagana; milestone pozostaje bez zmian do czasu PASS wszystkich trzech workflow.

## 2027-01-01 — Memory: configurable local retention policy
- Added immutable `MemoryRetentionPolicy` with validated default and per-kind TTL rules.
- Integrated opt-in policy application into `MemoryManager`; explicit per-write TTL takes precedence and existing no-policy behavior remains unchanged.
- Added explicit `MemoryManager.purge_expired_memory()` facade and exported the policy from the memory package.
- Added tests for defaults, per-kind overrides, explicit overrides, immutability and invalid values.
- Updated memory documentation, the module catalog source and its published documentation. No automatic conversation capture, inference, network transfer, or background cleanup worker was enabled.
- CI verification for this change set is pending; do not mark Memory fully ready until required workflows pass.

## 2027-01-01 — AI Gateway: offline contract tests and package API
- Added offline unit coverage for default-disabled behavior, OpenRouter request construction, missing credentials/pricing, preflight budget rejection, and conservative settlement after unknown provider outcomes.
- Exported the supported gateway client and budget primitives from `models`.
- Expanded `docs/MODELS.md` with the offline verification scope and explicit owner-controlled activation gates.
- No live provider request, API key, paid inference, or production activation was used. Full CI verification is pending for this commit series.



## 2026-12-21 — Potwierdzenie CI integracji Product Factory v2
- Dla końcowego commita `8146330d6430b998246c8cb2dc6ad9da79db3ce1` zakończyły się sukcesem trzy wymagane workflow: Astra tests (run 50838336254), Astra macOS compatibility tests (50838336062) i Astra Windows installer (50838336075).
- Weryfikacja objęła commit z przywróconą integracją BusinessPipeline/CLI; poprzednie nieudane i anulowane runy nie są zaliczane.
- Skorygowano dokumentację, która nadal opisywała ZIP v2 jako niezintegrowany.


## 2026-12-21 — Testy graniczne Product Factory v2 assets
- Dodano test odrzucenia zastrzeżonej nazwy manifestu w assets oraz test integralności zatwierdzonego index.html dla jawnie przekazanych plików.
- Wynik CI dla tego bloku oczekuje; nie zaliczać testów ani nie zwiększać milestone przed potwierdzeniem.


## 2026-12-23 — Korekta testu Product Factory v2 assets
- Poprawiono błędne oczekiwanie testu: `assets/MANIFEST.JSON` jest legalnym zagnieżdżonym zasobem i nie koliduje z zarezerwowanym głównym wpisem `manifest.json` ZIP.
- Nowy test sprawdza zachowanie zasobu w archiwum oraz pozytywny wynik pełnej weryfikacji paczki.
- Commit: `5db0f758b5672c82853d48330959ec23efe14729`; pełne CI oczekuje.

## 2026-12-24 — Product Factory v2 assets
- Dodano testy integracyjne pustego katalogu assets oraz zachowania zagnieżdżonych zasobów w ZIP v2.
- Weryfikacja nowego bloku oczekuje na CI dla końcowego commita; milestone bez zmian do czasu PASS.



## 2026-12-25 — Product Factory: bezpieczna lista assets
- Dodano `BusinessPipeline.list_product_assets` i CLI `/product-assets <id>` do przeglądu metadanych (ścieżka, rozmiar, SHA-256) bez wykonywania plików.
- Dodano walidację UUID/produktu, ochronę przed symlinkami i plikami specjalnymi oraz limity liczby i rozmiaru zasobów.
- Dodano testy jednostkowe/integracyjne; oczekują na pełne CI dla nowego SHA. Brak deklaracji ukończenia przed potwierdzeniem.



## 2026-12-25 — Testy graniczne listy assets
- Dodano testy limitu 128 plików i 2 MiB na plik dla bezpiecznego podglądu assets.
- Brak workflow Actions dla commita testowego; testy pozostają niezweryfikowane do czasu uruchomienia CI na aktualnym HEAD.



## 2026-12-25 — Odbiór bezpiecznej listy assets
- Poprawiono dwa błędne dosłowne separatory `\
` w CLI i teście; poprawki potwierdzono kompilacją i pełnymi testami.
- Dla commita `3a518b66a0978f03ab129e7e64cef95c64030a43` wszystkie wymagane workflow zakończyły się sukcesem: Astra tests `51843741319`, macOS compatibility `51843741351`, Windows installer `51843741283`.
- Windows installer został zbudowany, zainstalowany, uruchomiony, odinstalowany i przeszedł kontrolę zachowania danych użytkownika; artefakt został opublikowany w GitHub Actions.


## 2026-12-25 — Stabilność snapshotu assets
- Dodano test potwierdzający spójny snapshot assets ZIP v2 przy zmianie źródłowego pliku już po odczytaniu jego bajtów.
- Naprawiono formatowanie sekwencji `\\n` w historii stanu i dokumentacji architektury.
- Test nowego commita wymaga potwierdzenia przez GitHub Actions.


## 2026-12-25 — Odbiór snapshotu assets ZIP v2
- Stabilność snapshotu potwierdzona przez Astra tests, macOS compatibility i Windows installer dla commita `57b9a51`.
- Artefakt instalatora Windows został zbudowany i przeszedł smoke test instalacji/deinstalacji z ochroną danych użytkownika.
- Rozpoczęto kolejny zestaw testów granicznych pipeline assets: limity per-file/total, zagnieżdżony symlink, kolizje case-insensitive i pliki specjalne.


## 2026-12-25 — Walidacja kolizji nazw assets
- Automatyczne pakowanie i listowanie assets odrzuca teraz ścieżki różniące się wyłącznie wielkością liter.
- Test uwzględnia ograniczenia systemów plików niewspierających równoległych nazw różniących się wielkością liter.


## 2026-12-25 — Równoległa orkiestracja agentów
- Dodano ograniczone wykonywanie do trzech niezależnych specjalistów w osobnych wątkach oraz komendę `/orchestrate-parallel`.
- Specjaliści działają bez narzędzi workspace i bez rekurencyjnej delegacji; dotychczasowy tryb sekwencyjny pozostaje dostępny.
- Weryfikacja nowego kodu oczekuje na pełne CI dla zintegrowanego brancha.


## 2026-12-25 — Pełny katalog modułów, architektura i roadmapa
- Rozszerzono dokumentację architektury o warstwy, entrypointy, magazyny danych, granice zaufania i przepływ produktu.
- Zaktualizowano katalog 14 modułów na podstawie `core/module_catalog.py`; statusy pozostają evidence-based.
- Rozbudowano roadmapę o bramki dla Product Factory, desktopu, AI, cloud, CRM, automatyzacji, security i pierwszego klienta.
- Skorygowano opis modułu agentów, który nadal określał role specjalistyczne jako planowane mimo implementacji.


## 2026-12-25 — Równoległa orkiestracja i polska demonstracja
- Dodano bezpieczną równoległą orkiestrację do trzech specjalistów, bez narzędzi workspace i z dokładnym sprawdzaniem typów executor/registry.
- Zaktualizowano opisy ról i dodano regresję blokującą próby wywołania narzędzi przez specjalistów.
- Dodano polską wersję fikcyjnej strony demo, przełącznik PL/EN i podpięcie polskiego wariantu w portfolio.
- Pełne CI dla aktualnego HEAD jest wymagane przed integracją z master.


## 2026-12-25 — Utwardzenie CI i workflow release
- Usunięto uprzywilejowany workflow automatycznego nakładania archiwów patch.
- CI testów, macOS i instalatora obejmuje teraz branch roboczy, master oraz PR-y kierowane do master.
- Uprawnienia publikowania GitHub Release ograniczono do osobnego joba; joby weryfikujące nie mają tokena zapisu.


## 2026-12-25 — Integracja Astra City z master
- PR #3 został scalony do master w merge commit `dbb30c79fd88c3283d94029431e3cf2932d091b3`; poprzedni master zachowano na branchu backup.
- Dla dokładnego head PR wszystkie wymagane workflow zakończyły się sukcesem: testy Linux/Windows, Python 3.12/3.13, PostgreSQL/cloud integration, demo Product Factory, macOS 3.12/3.13 oraz build i smoke-test instalatora Windows.
- Demo Product Factory zostało wygenerowane przez rzeczywisty pipeline i opublikowane jako artefakt ZIP; instalator Windows został zbudowany i opublikowany jako artefakt.
- Post-merge CI na merge commicie master pozostaje do potwierdzenia. Generator nadal jest ograniczony do statycznych stron; public cloud/customer data i płatności pozostają wyłączone.


## 2026-12-25 — Dokumentacja orkiestracji i bezpiecznych pakietów usług
- Zaktualizowano dokumentację rejestru agentów: rozróżnia tryb sekwencyjny i równoległy, opisuje granice narzędzi specjalistów oraz limity.
- Dodano wewnętrzny przewodnik pakietów usług, oparty na rzeczywistych możliwościach generatora statycznych stron i istniejącym estymatorze cen.
- README dokumentuje powtarzalne budowanie fikcyjnego demo Product Factory.
- Windows installer workflow obejmuje teraz zmiany dokumentacji, aby kontrola instalatora mogła być powtarzana na finalnych checkpointach dokumentacyjnych.


## 2026-12-25 — Walidacja lokalnych odnośników demo
- Dodano automatyczny test lokalnych linków i kotwic w demo PL/EN oraz portfolio.
- Test potwierdza istnienie plików docelowych, istnienie kotwic oraz blokuje ścieżki wychodzące poza katalog `web/`.
- Pełny odbiór wymaga Astra tests, macOS compatibility i Windows installer dla końcowego SHA.


## 2026-12-25 — Audyt Astra City i odbiór lokalny
- Zweryfikowano commit `3ad757037aeb958355b2df41a5f4873eef3fffef` na `work/pc-first-no-model`; wszystkie trzy wymagane workflow GitHub Actions zakończyły się sukcesem.
- Lokalnie: 963 testy PASS, 9 PostgreSQL testów pominiętych z powodu braku lokalnego `DATABASE_URL`; osobny job PostgreSQL CI PASS.
- PASS: kompilacja wszystkich pakietów Python, składnia JavaScript, składnia skryptów Bash oraz lokalne zbudowanie i weryfikacja fikcyjnej paczki Product Factory ZIP v2.
- Uzupełniono punkt wznowienia o rzeczywiste ograniczenia, otwarte bramki produktu i status modułów. Nie zmieniano kodu funkcjonalnego, master, nie scalano ani nie wdrażano.


## 2026-12-25 — Bezpieczne nazwy ścieżek ZIP na Windows
- Product Factory odrzuca zastrzeżone nazwy urządzeń Windows w każdym segmencie ścieżki, również z rozszerzeniem i cyframi superskryptowymi.
- Dodano 16 testów regresyjnych (12 odrzuceń i 4 dozwolone podobne nazwy).
- Lokalnie: 979 testów PASS, 9 pominiętych z powodu braku lokalnego PostgreSQL; kompilacja Python, składnia JS i Bash PASS.
- Pełne CI dla commita testowego oczekuje; bez deklaracji ukończenia przed potwierdzeniem.


## 2026-12-25 — CSS security inspection correction
- Fixed over-escaped whitespace regexes in static HTML QA so legacy CSS `behavior` declarations are actually detected. Existing regression tests cover `behavior:none` and `-moz-binding:none`.
- Full CI is required for the exact correction commit; no completion percentage increase is claimed.


## 2026-12-25 — CSS comment-obfuscation hardening
- Static HTML QA strips CSS comments before checking active URL/import/expression/legacy behavior tokens, rejects incomplete comments and backslash escapes, and includes regression cases for comment-split tokens in style attributes and style elements.
- CI for the final branch head is required before accepting the change.


## 2026-12-25 — Backup archive path hardening
- Hardened ZIP backup creation and restoration against Windows device names (including COM/LPT superscript variants and CONIN$/CONOUT$), NTFS alternate data streams, control characters, trailing dots/spaces, raw empty/dot segments, oversized path components, and case/Unicode-normalized collisions.
- Added adversarial restore and backup-source tests. Local backup module result: 49 passed; full suite and CI must verify the final branch head.


### Local verification after backup ZIP hardening — 2026-12-25
- Full suite: **1009 passed, 9 skipped, 0 failed** (10.15 s); skipped cases require a local PostgreSQL `DATABASE_URL`.
- Backup/restore module: **49 passed**, 87% statement coverage.
- Python compileall, two primary JavaScript syntax checks, and four Bash script syntax checks: PASS.
- 25,000 random archive-path sanity inputs produced no exceptions; valid POSIX and Unicode paths remained accepted.
- GitHub Actions for branch SHA `2a73a1396cac6f158e5648398ba130a63d8fb291` remained pending at the time of this record.


## 2026-12-25 — Backup ZIP: błędne sekwencje Unicode
- Walidator nazw archiwum odrzuca teraz nieprawidłowe sekwencje Unicode (lone surrogates) bez propagowania wyjątku kodowania.
- Dodano regresje dla nieparzystego surogatu i kolizji nazw po normalizacji NFC/NFD.
- Weryfikacja poprawki wymaga pełnego CI na końcowym SHA; nie przypisuje się jej wcześniejszym wynikom.


## 2026-12-25 — Backup ZIP: spójność walidacji nazw źródłowych
- Tworzenie kopii katalogu odrzuca teraz znormalizowane kolizje ścieżek NFC/casefold, tak samo jak odtwarzanie.
- Dodano regresje dla kolizji case-only i NFC/NFD; archiwum nie jest publikowane po odrzuceniu.
- Pełne CI dla nowego SHA jest wymagane przed uznaniem poprawki za zweryfikowaną.


## 2026-12-25 — Product Factory ZIP: normalizacja Unicode
- Generator manifestu i verifier ZIP v2 odrzucają teraz pełne ścieżki kolidujące po NFC + casefold.
- Nieprawidłowe Unicode jest odrzucane jako błąd walidacji.
- Dodano regresje manifestu i archiwum; wymagane pełne CI dla nowego SHA.


## 2026-12-25 — Cloud authentication rate limiting
- Zastąpiono limiter, który wypierał aktywne wpisy po osiągnięciu pojemności, wspólnym bounded sliding-window limiterem odrzucającym nowe klucze przy pełnym limicie.
- Dodano regresję potwierdzającą, że aktywny licznik nie może zostać wyzerowany przez rotację tożsamości.
- Weryfikacja nowego SHA wymaga pełnego CI.


## 2026-12-26 — Cloud auth: limity konta i IP
- Dodano niezależne ograniczenia prób logowania/rejestracji na konto i źródłowy adres IP, aby rotowanie e-maili lub IP nie omijało limitu.
- Zachowano twarde limity pamięci; pojemność wyczerpana oznacza odmowę nowych kluczy, bez usuwania aktywnych liczników.
- Dodano testy regresyjne obu scenariuszy obchodzenia limitów. CI dla końcowego SHA oczekuje na zakończenie.


## 2026-12-26 — Cloud auth: blokada alokacji kont po limicie IP
- Limiter źródłowego IP jest sprawdzany przed limiterem kont. Żądania z już zablokowanego IP nie tworzą kolejnych bucketów dla rotowanych e-maili.
- Dodano test regresyjny wyczerpania pojemności limitera kont przez zablokowane IP.
- Weryfikacja nowego SHA wymaga pełnego CI.


## 2026-12-26 — Cloud auth: odbiór poprawki limitera

- Dla commita `adbced3447624526512aa5526d3e0b59b3dd090c` pełny lokalny zestaw: **1020 passed, 9 skipped, 0 failed**; cloud/security subset: **60 passed**.
- GitHub Actions dla dokładnego SHA: Astra tests `51862856763`, macOS compatibility `51862856755`, Windows installer `51862856754` — wszystkie **completed/success**.
- Instalator Windows przeszedł build oraz smoke test instalacji, uruchomienia, deinstalacji i zachowania danych użytkownika.


## 2026-12-26 — Product Factory: blokada ukrytych zewnętrznych żądań HTML
- QA statycznych stron odrzuca teraz atrybuty `background`, `ping` i `attributionsrc`, aby ograniczyć zewnętrzne pobieranie zasobów i raportowanie po kliknięciu.
- Dodano test regresyjny obejmujący wszystkie trzy atrybuty. Weryfikacja nowego SHA wymaga pełnego CI.


## 2026-12-26 — Product Factory: zewnętrzne atrybuty URL
- Dodano blokowanie `background`, `ping` i `attributionsrc` w QA statycznego HTML oraz test regresyjny.
- Lokalnie: 17 testów jakości i pełny zestaw 1021 PASS, 9 SKIPPED, 0 FAIL; demo ZIP ponownie zbudowane i zweryfikowane.
- Pełne CI dla commita `707832c8` pozostaje pending; nie deklarować VERIFIED przed jego zakończeniem.


## 2026-12-26 — Odbiór hardeningu statycznego HTML

- QA odrzuca `background`, `ping` i `attributionsrc`; dodano regresję dla ukrytych zewnętrznych pobrań i żądań raportujących.
- Lokalnie: **1021 passed, 9 skipped, 0 failed**; 17 testów jakości PASS; demo ZIP verified.
- Pełne CI dla końcowego checkpointu `3a5412b5` (identyczne drzewo kodu co `707832c8`): Astra tests, macOS compatibility i Windows installer — wszystkie wymagane workflow PASS, w tym package smoke i pip-audit.


## 2026-12-26 — Backup/restore: bounded archive input and FIFO safety
- Restore odrzuca teraz FIFO i inne pliki niebędące zwykłym plikiem bez blokowania; otwiera wejście z ochroną przed symlink/race i porównuje inode/metadane.
- Dodano limit rozmiaru wejściowego ZIP oraz ochronę przed usunięciem archiwum wejściowego, gdy znajduje się wewnątrz zastępowanego katalogu.
- Dodano trzy testy regresyjne. Lokalnie: backup 56 PASS; pełny zestaw 1024 PASS, 9 SKIPPED, 0 FAIL. CI dla nowego SHA oczekuje.


## 2026-12-26 — Backup/restore: bezpieczne wejście ZIP

- Restore odrzuca FIFO, katalogi i pliki specjalne bez blokowania; używa sprawdzonego deskryptora i weryfikuje tożsamość/metadane pliku.
- Dodano niezależny limit skompresowanego archiwum, ochronę przed samousunięciem źródła archiwum przy wymianie katalogu i trzy testy regresyjne.
- Lokalnie: backup 56 PASS; pełny zestaw 1024 PASS, 9 SKIPPED, 0 FAIL; demo package verified.
- Pełne workflow push/PR Astra tests, macOS compatibility i Windows installer dla `f0493c08` — PASS.


## 2026-12-26 — Order intake: kontrola wymiarów JPEG/WebP
- JPEG SOF i WebP VP8X/VP8/VP8L są parsowane pod kątem wymiarów; limit 10000 px na bok i 20 mln pikseli dotyczy PNG/JPEG/WebP.
- Dodano testy poprawnych wariantów WebP oraz odrzucania obrazów o nadmiernych wymiarach. Lokalnie: 48 testów intake i pełny zestaw 1033 PASS, 9 SKIPPED, 0 FAIL.
- CI dla nowego SHA oczekuje.


## 2026-12-26 — Korekta fixture JPEG/WebP
- Artefakt z commita `ab9b2d4` ujawnił podwójne escapowanie bajtów w dwóch fixture testowych. Poprawiono źródło testów; wynik 1033 PASS z kopii roboczej nie jest przypisywany do poprzedniego commita.
- Pełny zestaw i CI nowego commita muszą zostać ponowione.


## 2026-12-26 — Odbiór limitów wymiarów JPEG/WebP
- JPEG SOF i WebP VP8X/VP8/VP8L są sprawdzane przed zapisaniem obrazu referencyjnego. PNG/JPEG/WebP mają wspólny limit 10000 px na bok i 20 mln pikseli.
- Pełny lokalny zestaw z artefaktu dokładnego SHA: 1033 PASS, 9 SKIPPED, 0 FAIL; intake + backup 104 PASS; demo ZIP verified.
- Astra tests, macOS compatibility i Windows installer — wszystkie workflow push/PR dla `fcb4508c` zakończone PASS.


## 2026-12-26 — Audyt statusu i synchronizacja roadmapy
- Skorygowano nieaktualny SHA w bieżącym stanie `docs/ROADMAP.md` i zapisano wyniki sześciu workflowów dla dokładnego HEAD `33b29f1a`.
- Zaktualizowano status potwierdzonych testami obszarów Product Factory assets, równoległej orkiestracji i cloud authentication; ręczne bramki pozostały otwarte.


## 2026-12-26 — Pełny lokalny test źródła z GitHub Actions
- Pobrano artefakt źródłowy workflow `51867089746` dla SHA `33b29f1a` i uruchomiono pełny zestaw: 1033 PASS, 9 SKIPPED, 0 FAIL.
- Python compileall, składnia Bash i składnia JavaScript — PASS.


## 2026-12-26 — Product Factory asset traversal limits
- Dodano limity 512 katalogów i 16 poziomów dla skanowania assets w generatorze paczek i API listującym zasoby.
- Dodano cztery testy regresyjne i dokumentację bezpieczeństwa/architektury.


## 2026-12-26 — ZIP v2 adversarial tests
- Dodano regresje dla wysokiego współczynnika kompresji, nieobsługiwanej metody kompresji i wpisów symlink.


## 2026-12-26 — Module catalog drift guard
- Dodano skrypt i testy sprawdzające zgodność dokumentacji katalogu modułów z definicjami w kodzie.
- Uzupełniono opis limitów Product Factory assets.

- Test CLI audytu katalogu potwierdza niezerowy kod wyjścia przy wykrytym driftcie.


## 2026-12-26 — Product Factory bounded directory enumeration
- Dodano limit 640 wpisów katalogowych egzekwowany podczas skanowania, przed sortowaniem, dla listowania assets i tworzenia paczek.
- Dodano regresje dla przekroczenia limitu.


## 2026-12-26 — Product Factory hardening and full verification
- Ograniczono skanowanie assets do 512 katalogów, 640 wpisów i 16 poziomów.
- Dodano adversarial testy ZIP v2 oraz automatyczny audyt driftu katalogu modułów.
- Dokładny kodowy SHA `457013f` przeszedł lokalnie 1045 testów (9 pominiętych lokalnie z powodu braku `DATABASE_URL`) oraz wszystkie sześć workflowów GitHub Actions push/PR.
- PostgreSQL 16 integration, macOS/Windows compatibility, Windows installer smoke test i demo ZIP — PASS.

- Doprecyzowano znaną granicę TOCTOU w skanowaniu assets i pozostawiono pełne zabezpieczenie wyścigów jako otwarte zadanie.


## 2026-12-26 — Product Factory: descriptor-relative asset traversal on POSIX
- Asset traversal on supported POSIX systems now pins workspace/products/product/assets directory descriptors, opens child directories relative to their pinned parent with `O_NOFOLLOW`, checks device/inode identity, and reads asset bytes through a verified file descriptor.
- Added deterministic race regressions for directory-to-symlink replacement, file-to-symlink replacement, and directory replacement by a different directory, plus descriptor cleanup on an `fstat` failure and a forced compatibility-fallback test for listing/package creation.
- Windows retains the compatibility path-based implementation; equivalent Windows reparse-point/handle-relative hardening remains open and is explicitly documented.
- Local verification of the modified source: 1050 passed, 9 skipped, 0 failed; module catalog, compileall, Bash/JavaScript syntax and demo ZIP verification passed. Full CI for the new Git commit is required before accepting the change.


## 2026-12-26 — Odbiór descriptor-relative asset traversal i CI cross-platform
- Dokładny kodowy SHA `7574ddfb4ff2faf33d3b7bf56030fa1b224d5ce9`: Astra tests push/PR, macOS compatibility push/PR, PostgreSQL/cloud integration, Windows installer build/smoke test/uninstall data safety, package smoke, dependency audit i demo product ZIP — PASS.
- Lokalny test artefaktu źródłowego pobranego z tego SHA: compileall PASS; **1050 passed, 9 skipped, 0 failed**.
- Demo ZIP v2 niezależnie zweryfikowany; `verified: true`, `index.html` 2815 bajtów.
- PR #4 pozostaje otwarty; master bez zmian. Render autoDeploy jest wyłączony dla obu usług; nie wykonano wdrożenia.
- Pozostaje otwarte: Windows reparse-point TOCTOU, ręczny odbiór PC, restore/rollback, review prawny/prywatności, aktywacja płatności i live cloud verification.


## 2026-12-26 — Audyt źródła SHA 57f9832 i synchronizacja dokumentacji

- Pobrano dokładny artefakt źródłowy z GitHub Actions i lokalnie uruchomiono pełny zestaw: **1050 passed, 9 skipped, 0 failed**; compileall, Bash/JavaScript syntax i katalog modułów — PASS.
- Zbudowano lokalne demo Product Factory: ZIP 1646 B, `verified: true`, CRC PASS.
- Potwierdzono push Astra tests (Linux/Windows, Python 3.12/3.13, PostgreSQL integration i demo package) oraz Windows installer verify/build/install/run/uninstall — PASS; macOS push run pozostawał pending w chwili zapisu. PR checks dla trzech workflow — PASS.
- Zaktualizowano roadmapę i katalog modułów: audyt driftu jest już zaimplementowany; POSIX descriptor-relative traversal ma potwierdzone testy; Windows TOCTOU pozostaje otwarte.
- Udokumentowano decyzję o PayPal jako docelowym providerze. Obecny adapter Stripe jest legacy i nie jest skonfigurowany; migracja PayPal pozostaje do implementacji.


## 2026-12-26 — Korekta stanu dokumentacji projektu

- Zsynchronizowano roadmapę, katalog modułów i dokumentację płatności z potwierdzonym kodem: audyt driftu katalogu jest wdrożony, POSIX descriptor-relative traversal jest zweryfikowany, a Windows TOCTOU pozostaje otwarte.
- Odnotowano decyzję o PayPal jako providerze docelowym i oznaczono Stripe jako adapter legacy, bez aktywacji płatności.
- Commity synchronizacji dokumentacji: `4bebc50`, `a663642`, `f39c3eb`, `a4d58a0`, `5e306da`.


## 2026-12-26 — Korekta instrukcji płatności

- Usunięto przestarzałe instrukcje aktywacji Stripe z dokumentacji operacyjnej. PayPal pozostaje docelowym providerem, ale jego adapter sandbox/live nie został jeszcze zaimplementowany ani skonfigurowany.
- Dodano wymagane bramki: PayPal OAuth, tworzenie i capture order, oficjalna weryfikacja webhooków, idempotencja, migracje PostgreSQL i testy integracyjne.


## 2026-12-26 — Izolowany backup/restore drill

- SQLite backup/restore round-trip — PASS.
- Directory ZIP backup/restore swap round-trip — PASS.
- Corrupt ZIP rejection preserved the pre-existing target directory — PASS.
- Test wykonano lokalnie w izolowanym katalogu tymczasowym; produkcyjny restore, PC acceptance i RPO/RTO pozostają otwarte.


## 2026-12-26 — PayPal Sandbox adapter i capture flow

- Dodano OAuth client-credentials, PayPal Orders v2, idempotentne UUID request IDs, bezpieczne approval URL i blokadę Live.
- Dodano authenticated capture endpoint, tenant/order binding, kontrolę kwoty i referencji oraz panelowy powrót z PayPal.
- Dodano oficjalną weryfikację webhooków PayPal i atomowe rozliczenie capture w PostgreSQL; Stripe pozostał wyłącznie ścieżką legacy.
- Dodano testy mocked gateway/Cloud oraz PostgreSQL tenant-isolation, capture i deduplikacji; CI końcowego SHA oczekuje.

## 2026-12-26 — Trwała orkiestracja agentów

- Dodano lokalny AgentRunStore w istniejącej bazie astra.db: historia uruchomień, hash zadania, ograniczenia payloadów, retencja 500 rekordów, POSIX file mode 0600 i lease wznowienia.
- CLI udostępnia /orchestrations oraz /orchestration-resume; ponowienie całego zadania jest dozwolone wyłącznie dla ról bez narzędzi workspace.
- Dodano testy magazynu, odtwarzania po awarii, lease, odmowy wznowienia niebezpiecznych ról i integracji z AgentOrchestrator.
- CI dla końcowego SHA oczekuje; nie oznaczać zmian jako zweryfikowane przed PASS.


## 2026-12-26 — Weryfikacja końcowego checkpointu PayPal + agent orchestration

- Końcowy SHA kodowo-dokumentacyjny: ca82a82744a1aad021a4edc00f871f79687ee9dc na work/pc-first-no-model.
- GitHub Actions push i pull_request: Astra tests — PASS; Astra Windows installer — PASS; Astra macOS compatibility — PASS.
- Linux Python 3.12: 1090 passed, 11 skipped. Linux Python 3.13: 1090 passed, 11 skipped.
- Windows Python 3.12: 1060 passed, 41 skipped. Windows Python 3.13: 1060 passed, 41 skipped.
- macOS Python 3.12: 1085 passed, 16 skipped. macOS Python 3.13: 1085 passed, 16 skipped.
- PostgreSQL 16 cloud integration: 11 passed. Wheel install, CLI startup, worker entry point, uninstall, Windows installer build and uninstall data-safety smoke tests — PASS.
- Demo Product Factory artifact downloaded and independently checked: nested ZIP valid; inner package contains index.html (2815 bytes) and manifest.json (159 bytes); CRCs readable.
- Lokalnie w odizolowanym runtime: compileall PASS; 56 nowych/zmienionych testów PayPal + orchestrator/store PASS. Pełny lokalny pytest miał 1 timeout w istniejącym named-pipe/FIFO subprocess teście backupu (3 s limit w tym runtime); pełne macierze CI dla Linux/Windows/macOS przeszły.
- PR #4 pozostaje otwarty i niescalony do master. Nie wykonano deployu, realnego PayPal Sandbox, Live payment ani operacji finansowych.


## 2026-12-26 — Windows Product Factory handle hardening and final CI

- Added pinned Windows workspace/product directory handles and CreateFileW file reads with OPEN_REPARSE_POINT.
- Added final-path containment and file identity/size/mtime checks before/after reading; rejected final/parent/product-root reparse points.
- Added Windows-specific adversarial tests and preserved legacy root-level artifact compatibility.
- CI push and PR all PASS: Linux 3.12/3.13 1090 passed/11 skipped; Windows 3.12/3.13 1065/41; macOS 3.12/3.13 1085/21; PostgreSQL 16 11 passed.
- Windows installer build/verify, package smoke, CLI/worker startup, uninstall safety and demo Product Factory artifact — PASS.
- Full local suite on exact SHA 342f: 1090 passed, 16 skipped, 0 failed; compileall PASS.
- Residual: Windows directory enumeration is still bounded path-based scandir, not fully handle-relative. PayPal Sandbox external E2E, Cloud production, physical PC acceptance, complete application/store generator, per-step agent checkpoints and production restore remain open.


## 2026-12-26 — Per-role orchestration checkpoints and hard-link rejection

- Added durable per-role SQLite checkpoints and a 60-second lease heartbeat; resume re-runs only unfinished tool-free specialist roles.
- Added sequential and parallel partial-failure/resume regression tests, checkpoint state validation and heartbeat coverage.
- POSIX and Windows Product Factory file readers now reject files with multiple hard links.
- Local verification on the source artifact for base SHA 342f279: compileall PASS; 1096 passed, 16 skipped, 0 failed. Windows-specific cases remain platform-skipped in Linux runtime; final Windows CI is required.


## 2026-12-26 — Native Windows handle-relative asset enumeration

- Replaced the Windows path-based scandir fallback with GetFileInformationByHandleEx FileIdBothDirectoryInfo enumeration over pinned directory handles.
- Added restart/continuation handling, bounded buffer growth, child final-path validation, reparse/device rejection, and a Windows junction-escape regression test.
- Local Linux verification: compileall PASS; 1096 passed, 17 skipped, 0 failed. The Windows-only enumerator test is platform-skipped locally and awaits Windows CI on this SHA.


## 2026-12-26 — Windows junction path-guard hardening

- `resolve_confined_path` now rejects Windows junction components as well as symbolic links.
- Added a Windows-only regression test that creates a real junction and verifies access is denied.
- Full Windows 3.12/3.13 CI is required for acceptance.


## 2026-12-26 — Windows junction path-guard acceptance

- Extended `resolve_confined_path` to reject Windows junction components alongside symbolic links and path traversal.
- Added a Windows-only regression test that creates a real junction and verifies that a path through it is denied.
- Full GitHub Actions push and pull-request workflows passed for code SHA `491b3ceba0ad5a2d2119b12b2a9ef00f4fc590b9`: Astra tests, macOS compatibility, and Windows installer (six workflow runs total).
- Windows Python 3.12/3.13 junction test, PostgreSQL/cloud integration, demo package verification, and installer smoke/build checks passed.
- Path resolution is not itself a race-free open primitive; callers exposed to concurrent untrusted writers must continue using pinned handles or descriptor-relative operations.


## 2026-12-26 — Odbiór Windows junction guard

- Aktualny HEAD dokumentacyjny `1e9503d`: Astra tests, macOS compatibility i Windows installer push — PASS.
- Kodowy hardening Windows junction/handle-relative enumeration został wprowadzony w `491b3ce`; kolejne commity `6e23069` i `1e9503d` synchronizują dokumentację i zapisują granicę TOCTOU.
- Następny blok: audyt i deterministyczny generator statycznej aplikacji Product Factory; bez modeli, usług zewnętrznych, hostingu i publikacji. Nie utożsamiać generatora stron z kompletnym generatorem sklepów.


## 2026-12-26 — Product Factory static application generator

- Added a bounded, versioned JSON manifest contract and deterministic offline renderer for static multi-view applications.
- Integrated `build_static_application` into the product lifecycle; generated HTML and its SHA-256-linked application manifest are included in ZIP v2 handover.
- Added deterministic, adversarial, accessibility-QA and end-to-end local pipeline tests. CI is required before acceptance.


## 2026-12-26 — Static application CLI and demo integration

- Added a workspace-only `/product-application` CLI command with bounded JSON input and audit logging.
- Updated the fictional Northline Home CI demo to use the multi-view static application generator and include the SHA-256-linked application manifest in ZIP v2.
- Added CLI path/size tests and demo package manifest verification; documented schema v1 and its non-goals.


## 2026-12-26 — Odbiór generatora statycznych aplikacji i CLI

- Dla HEAD `0dc6a0f7f82de9305fa5783efa41c9c08081bf37` wszystkie trzy PR workflow zakończyły się sukcesem: Astra tests `52018851767`, macOS compatibility `52018851751`, Windows installer `52018851763`.
- Push Astra tests `52018847799` i macOS compatibility `52018847826` również PASS; push Windows installer `52018847820` pozostawał w toku podczas aktualizacji tego wpisu.
- Zweryfikowany zakres obejmuje CLI manifestu, obsługę błędnego/duplikowanego/nadmiernie zagnieżdżonego JSON, statyczny generator wielowidokowy, demo Northline Home i ZIP v2.
- Etap 1 nie jest ukończony: ręczny odbiór PC, browser/desktop E2E, restore/rollback, niezależny security/privacy review oraz prawna gotowość do danych klientów pozostają otwarte. Brak merge/deploy/live payments.


## 2026-12-26 — Static application acceptance

- Final code SHA `0dc6a0f7f82de9305fa5783efa41c9c08081bf37`: all six push/PR workflow groups passed across Linux, Windows and macOS, Python 3.12/3.13; PostgreSQL integration, demo ZIP verification and Windows installer build/smoke tests passed.
- Added CLI manifest duplicate-key/depth hardening; verified demo artifact SHA-256 `ff1f73d90387241125a9af7bd2b55f312203f34c31cf1ef4883b3ffd6ea7f52f`.


## 2026-12-26 — CRM proposal decision and scope revision ledger

- Added append-only SQLite decision and revision ledgers with database triggers against update/delete.
- Proposal approval/rejection now requires exact explicit confirmation and records SHA-256 snapshots for the proposal and scope.
- Added tamper verification and linked proposal revisions that preserve the previously approved version.
- Added CLI commands for revision creation and history verification. This records local owner review only; it is not a client signature or proof of external acceptance.


## 2026-12-26 — CRM decision ledger acceptance

- Full push and PR CI passed on code SHA `c521c5ad25db2a0fa6bf0f3cc76b18631c56c5bd` across Linux, Windows and macOS, Python 3.12/3.13.
- Added append-only decision/revision triggers, explicit approval confirmation, SHA-256 snapshot verification, concurrent single-decision protection and linked scope revisions.
- PostgreSQL integration, demo package verification and Windows installer build/smoke passed. Local owner review records are not customer signatures.


## 2026-12-26 — Windows asset traversal race verification

- Added a Windows-only deterministic test proving pinned directory handles prevent parent-directory rename during asset enumeration.
- Full push and PR CI passed on code SHA `1db3bff0bcd3422dd0960a08a69247ece20985e4` across Linux, Windows and macOS, Python 3.12/3.13; PostgreSQL, demo package and installer workflows passed.


## 2026-12-27 — Audyt aktualnego HEAD i testów backup/restore

- Zsynchronizowano punkt wznowienia z HEAD `76fa78763d916e875de7b48e80a8034200b10a92` na `work/pc-first-no-model`.
- Odnotowano dodatkowe testy regresyjne backup/restore oraz aktualne statusy workflow; CI dla tego SHA pozostaje w toku, więc nie przypisano mu wyniku PASS.
- Etap 1 nadal nieukończony: ręczny PC/browser E2E, dynamiczny backend/sklep, niezależny security review, restore/rollback drill, PayPal Sandbox E2E i Cloud/legal readiness pozostają otwarte.


## 2026-12-27 — Planner input hardening

- Planner rejects non-text, blank, malformed-Unicode and oversized task inputs with stable validation errors.
- Inputs are normalized before prompt construction and capped at 255 KiB so the system prompt remains within BaseAgent's 256 KiB request bound.
- Added regression coverage for all rejection paths and the normalized successful path.
- Validation is pending CI for the resulting commit; no local test execution is claimed.


## 2026-12-27 — Planner input validation checkpoint

- Added bounded validation for planner tasks: non-text, blank, malformed Unicode and inputs above 255 KiB are rejected before model invocation.
- Added regression coverage for rejection paths, normalization and the 256 KiB final prompt ceiling.
- Audited branch divergence: work/pc-first-no-model is three commits ahead of verified checkpoint 76fa787; the three changes are not covered by that checkpoint's CI.
- Previous checkpoint CI passed on Linux/Windows, macOS and Windows installer, but must not be attributed to the newer planner changes. Current-head CI remains the acceptance gate.


## 2026-12-27 — Cloud request lifecycle hardening

- Removed background-job execution from authenticated GET /api/cloud/orders; listing orders is now read-only and does not trigger hidden work.
- Validate the HTTPS public base URL before creating a PayPal payment-request record, preventing orphan pending requests when checkout is not configured.
- Added regression coverage for read-only GET behavior and invalid checkout configuration.
- Full branch CI is required before accepting these changes; no local test run is claimed.


## 2026-12-27 — Static application CTA destination hardening

- Restrict external CTA links to syntactically valid public HTTPS destinations on the default port.
- Reject literal private, loopback and non-global IP addresses, localhost/local/internal/LAN hostnames, malformed DNS labels and non-standard ports.
- Preserve in-app anchor links and add adversarial regression coverage.
- DNS is not resolved at render time; a public hostname can still change its routing later.
- Exact-head cross-platform CI remains required before acceptance.


## 2026-12-27 — Durable orchestration resource bound

- Added a database-serialized admission limit of 16 active specialist orchestration runs across local processes.
- The SQLite store uses BEGIN IMMEDIATE for the count-and-insert transaction, preventing concurrent callers from racing past the active-run cap.
- Failed/completed runs release capacity; added a regression test for overflow rejection and slot reuse.
- Exact-head cross-platform CI remains required.

- Added a two-thread regression test proving concurrent admission cannot exceed the active-run cap.


- Extended orchestration admission hardening to retries: expired leases are converted to failed/resumable runs when new work is admitted, and resume operations also enforce the same active-run cap.
- Added regression coverage for stale-lease reclamation and resume-cap enforcement.


## 2026-12-27 — Cloud order status integrity

- Enforced a row-locked state machine for admin status changes: new → reviewed → proposal → won, with lost from any open state.
- Same-state updates are idempotent; terminal states cannot be reopened through the ordinary status endpoint.
- Added PostgreSQL integration coverage for invalid skips, valid progression, idempotency and terminal-state protection.
- Payment settlement remains separate and is recorded only through the verified webhook handler.

- Updated the Cloud admin panel to expose only the current status and its valid next transitions; terminal orders no longer show an editable status control.


## 2026-12-27 — Cloud/agent hardening CI accepted

- Exact code checkpoint e25a8be passed Astra tests on Linux and Windows (Python 3.12/3.13), macOS compatibility (Python 3.12/3.13), PostgreSQL/cloud integration and the Windows installer workflow.
- Counts: Linux 1138 passed / 20 skipped per Python version; Windows 1116 passed / 42 skipped per Python version; macOS 1133 passed / 25 skipped per Python version; PostgreSQL integration 12 passed.
- All package smoke tests passed; pip-audit reported no known vulnerabilities. Windows installer build, SHA-256 check, install/start/uninstall and user-data preservation passed. Customer demo package passed.
- The accepted source checkpoint is e25a8be9540846a17ee9eb407115b4bf890f25c6.

## 2026-12-27 — Izolacja limitu publicznych zapytań
- Usunięto wspólny globalny kubełek limitu `public-lead`, który mógł blokować wszystkich odwiedzających po osiągnięciu limitu przez łączny ruch.
- Dodano osobny limiter 10 prób / 15 minut na źródłowy adres IP oraz test regresyjny niezależności limitów między odwiedzającymi.
- CI dla końcowego commita testowego oczekuje; zmiana nie jest jeszcze oznaczona jako zaakceptowana.

- Znormalizowano adresy IPv4/IPv6 przed wyliczeniem klucza limitu; równoważne zapisy IPv6 nie pozwalają tworzyć osobnych kubełków. Nieprawidłowy/brakujący adres używa wspólnego kubełka awaryjnego.


## 2026-12-27
- Cloud: odrzucanie niepoprawnych tokenów sesji przed dostępem do bazy oraz kontrolowana obsługa niepoprawnych nagłówków CSRF.
- Tests: regresje dla wadliwych cookie/CSRF oraz zgodności poprawnych tokenów base64url.

- Cloud: wspólna kanonikalizacja adresu peer dla limiterów logowania/rejestracji i publicznych leadów, w tym IPv4-mapped IPv6 oraz bezpieczny kubełek fallback.

- Tests: naprawiono brakujący import helpera token_hash w nowych regresjach sesji/CSRF wykryty przez CI.


## 2026-12-27 — Pełne CI dokładnego HEAD

- Dla `0dc9c2b9c4f086402295a053eee961dccc294b4d` na `work/pc-first-no-model` wszystkie trzy wymagane workflow zakończyły się sukcesem: Astra tests (52091189255), macOS compatibility (52091189251) i Windows installer (52091189262).
- PR #4 pozostaje otwarty; brak merge do `master` i brak wdrożenia produkcyjnego.
- Potwierdzenie CI nie zamyka ręcznych bramek PC, backup/restore, live cloud, audytu bezpieczeństwa ani wymagań prawnych/prywatnościowych.


## 2026-12-27 — Utwardzenie nawigacyjnych URL statycznych artefaktów
- Inspektor statycznego HTML dopuszcza zewnętrzną nawigację wyłącznie do publicznych hostów HTTPS na porcie domyślnym 443.
- Odrzuca localhost, lokalne suffixy, prywatne/loopback/link-local i inne nieglobalne adresy IPv4/IPv6, niejednoznaczne hosty numeryczne oraz nieprawidłowe etykiety DNS.
- Zachowano lokalne kotwice dokumentu; walidacja nadal nie wykonuje DNS lookup.
- Dodano regresje dla negatywnych i pozytywnych przypadków URL. Pełne CI dla nowego HEAD jest wymagane przed uznaniem bloku za zaliczony.


## 2026-12-27
- Naprawiono błąd kolekcji testów statycznego HTML przez jawny import `pytest` wymagany przez parametryzowane regresje URL. Bez zmian w logice produkcyjnego walidatora.


## 2026-12-27 — Cloud public-origin hardening

- Shared strict HTTPS-origin validation between Cloud CORS configuration and PayPal return/cancel URLs.
- Rejects localhost, private/non-global IP literals, malformed DNS labels, credentials, application paths, query/fragment components and non-default ports.
- Checkout configuration is rejected before creating a payment-request row; added positive and negative regression cases.
- DNS is not resolved at validation time; exact-head CI is required before acceptance.


## 2026-12-27 — Cloud public-origin hardening accepted

- Exact code SHA `1b1102eb192bc063480f18c8826b3c1f03dcab77` passed Astra tests, macOS compatibility and Windows installer workflows.
- Linux: 1190 passed / 20 skipped per Python version; Windows: 1168 passed / 42 skipped per version; macOS: 1185 passed / 25 skipped per version.
- PostgreSQL/cloud integration, customer demo package, dependency audit and Windows installer smoke tests passed. No known dependency vulnerabilities were reported; the unpublished local Astra package is not covered by PyPI audit.


## 2026-12-27 — PayPal webhook payment-reference binding

- Hardened capture-event parsing: validate the payment-request UUID when `custom_id` or `invoice_id` is supplied, reject conflicting values, and preserve the provider-compatible path where both optional fields are absent.
- Added regressions for malformed/conflicting references, invoice_id fallback, and the optional-reference path; database settlement remains bound to the verified PayPal order ID and exact amount/currency.
- Full Linux/Windows/macOS and installer CI for the resulting commit is required before this change is accepted.


## 2026-12-27 — PayPal settlement compatibility and duplicate-capture integrity

- Preserved the existing verified-webhook compatibility path where PayPal omits optional `custom_id`; a supplied `custom_id`/`invoice_id` is validated and conflicting values are rejected.
- Hardened settled-request retries: only the already-recorded PayPal capture ID and amount are treated as an idempotent duplicate; a different capture ID for the same payment request is rejected.
- Added parser and PostgreSQL regression coverage. Full cross-platform CI is required on the resulting commit.


## 2026-12-27 — PayPal parser test harness correction

- Removed a duplicate test function definition that shadowed the explicit invoice_id fallback regression and left its fixture incomplete.
- No production behavior changed in this test-only correction; full CI on the latest branch head remains required.


## 2026-12-27 — Provider-neutral payment ledger replay integrity

- Hardened local payment-ledger idempotency: repeated provider event/payment identifiers are accepted as duplicates only when order, amount, currency and payment identity remain consistent.
- Reuse of an identifier with conflicting normalized payment data is rejected; added regression coverage.
- This ledger remains a local record and does not initiate transfers.


## 2026-12-27 — Stripe legacy capture replay integrity

- Hardened the legacy Stripe settlement duplicate path to compare the persisted Checkout Session, PaymentIntent, amount and currency before accepting a replay as idempotent.
- Added PostgreSQL regression coverage for a conflicting PaymentIntent after settlement.
- No payment or provider API call was performed; full CI on the resulting commit is required.


## 2026-12-27 — URL parser boundary validation

- Normalized malformed port, bracketed-host and IDNA URL errors in the browser security policy.
- Hardened PayPal approval URL persistence to handle malformed ports and reject non-provider hosts, non-default ports and credentials.
- Added malformed URL regressions to browser policy and PostgreSQL payment tests.


## 2026-12-27 — Cloud login KDF bounds and enumeration resistance

- Bounded login password input before PBKDF2 to prevent oversized request bodies from multiplying expensive KDF work.
- Added a fixed non-secret dummy PBKDF2 record so unknown-account login attempts execute the same verification path and return the same generic error.
- Added regressions for oversized/short/non-string password inputs and dummy-hash use.


## 2026-12-27 — 18-stream execution cycle

- Added an 18-stream execution tracker with three mandatory substeps per stream (54 tracked tasks).
- Mapped source, test and integration boundaries across API/auth, Cloud, payments, security, storage, agents, Product Factory, business, analytics, automation and release.
- Initial hardening is underway in authentication, URL policy, payment settlement, SQLite path safety, analytics/treasury and scheduler. No stream is declared complete before its CI/integration acceptance.


## 2026-12-27 — Critical SQLite gate/audit/workspace symlink protection

- Extended direct database-symlink rejection to the durable execution gate, hash-chained audit log and workspace metadata store.
- Expanded the shared regression suite from six to nine SQLite store constructors; the execution gate uses its fail-closed stable error.


## 2026-12-27 — Browser allowlist DNS-label validation

- Tightened BrowserPolicy host validation after IDNA normalization: reject underscores, empty labels, leading/trailing hyphens, overlong labels and repeated trailing dots before allowlist matching.
- Added regression cases for malformed labels that previously could match an allowed domain suffix.


## 2026-12-27 — SQLite entry-point coverage and DNS hostname consistency

- Added pre-resolution symlink rejection to seven additional local SQLite stores: model budget, order notifications, outreach, project registry, proposals, order intake and business pipeline.
- Expanded the common database-path regression coverage to 18 persistence entry points, including the existing AgentRunStore and EventBus guards.
- Aligned cloud public-origin, SecurityPolicy allowlist and static HTML URL hostname validation: malformed DNS labels, numeric top-level labels, repeated trailing dots and hyphen-boundary violations are rejected.
- Added URL/origin and database-symlink regression cases; exact-SHA CI is required before this block is accepted.


## 2026-12-27 — Remote model endpoint egress hardening

- Hardened `ModelConfig` so API credentials cannot be sent to localhost, private/link-local IPs, local DNS suffixes, malformed hostnames or non-default HTTPS ports through a misconfigured `AI_BASE_URL`.
- Kept redirect following disabled in the HTTP client; documented the remaining DNS resolution/egress boundary.
- Added regression coverage for private IPv4/IPv6, local DNS, malformed labels and custom ports.


## 2026-12-27 — Static-site CTA and localdomain hostname hardening

- Aligned both static-site CTA validators (legacy BusinessPipeline and v2 static-application specs) with final HTML QA: only public-style DNS hosts or globally routable IPs over HTTPS/443 are accepted.
- Rejected malformed trailing-dot/numeric-TLD hostnames and the legacy `localhost.localdomain` / `.localdomain` aliases across URL policy, Cloud origin, model endpoint and static-site validation.
- Added adversarial regression cases for private IPs, malformed DNS labels, localdomain aliases and non-default ports.


## 2026-12-27 — PayPal/Stripe checkout return URL hardening

- Added shared `security.public_url.is_public_https_url` validation for payment success/cancel destinations.
- Both payment gateways now reject private/local IPs, local DNS aliases, malformed DNS labels, credentials, fragments and non-default ports before any provider request.
- Added direct helper and adapter regressions; DNS resolution remains an infrastructure-level control.


## 2026-12-27 — Payment return URL hardening

- Added a shared public HTTPS destination validator for Stripe and PayPal checkout return/cancel URLs.
- Added regression coverage for loopback/private/link-local IPs, localdomain aliases, malformed DNS labels, credentials, fragments and non-default ports.


## 2026-12-27 — Browser allowlist local-host hardening

- Prevented local/special-use DNS suffixes from entering browser and SecurityPolicy allowlists or being navigated to, even if a suffix is explicitly configured.
- Added regression tests for localdomain, mDNS, internal, LAN and home.arpa hostnames.


## 2026-12-27 — Payment API redirect hardening

- Disabled automatic redirects for Stripe API calls and restricted final response URLs for both payment providers to their exact HTTPS API hosts on the default port.
- Added injected-opener regression tests for hostile redirect destinations and custom ports.


## 2026-12-27 — Rate limiter key-flood CPU bound

- Throttled global cleanup when the in-memory rate-limit key table is full, preventing attacker-controlled unknown keys from forcing a full-table scan on every denied request.
- Preserved fail-closed admission and bounded cleanup recovery; added stress-style regression tests.


## 2026-12-27 — Payment URL destination hardening
- Added shared public HTTPS URL validation for PayPal and Stripe checkout return/cancel URLs, including local/private IP, local DNS, malformed host, fragment and non-default-port rejection.
- Applied the same checks to provider-returned PayPal approval and Stripe checkout links before returning them to callers.
- Added adversarial unit tests that assert unsafe destinations are rejected before any network call.


## 2026-12-27 — Cloud worker per-claim fencing
- Replaced reusable worker identity as the Cloud job lease authority with a fresh opaque token per claim, without a schema migration (reuses the existing lease_owner column).
- Worker completion/failure now requires the claim token; added PostgreSQL regression coverage for reclaim by the same worker identity and stale-token rejection.
- PostgreSQL integration CI is required to verify the concurrency path on the resulting SHA.


## 2026-12-27 — Browser URL parser hardening
- Hardened SecurityPolicy URL input validation against whitespace, DEL/control characters and backslashes that browsers may normalize differently from Python URL parsers.
- Added regression cases for host-confusion backslashes, embedded path whitespace, DEL and malformed host suffixes.

- Follow-up: reject one-character DNS suffixes and invalid max-length configuration in the shared payment URL validator.


## 2026-12-27 — Agent orchestration lease fencing
- Added per-run opaque lease tokens to durable agent orchestration, including an additive SQLite schema migration for existing databases.
- Bound heartbeats, step transitions, finalization and failure updates to the current unexpired token; resume rotates the token.
- Added regression coverage for stale-worker attempts after resume. Full CI is required for the exact resulting SHA.


## 2026-12-27 — Verified security/orchestration checkpoint
- Verified code SHA `afe7a9e303c7ea418bf5a1f43fe82d5d9f37b5a3`: Astra tests PASS (1348 passed, 20 skipped on Ubuntu Python 3.12 and 3.13), Cloud/PostgreSQL integration PASS, macOS compatibility PASS on Python 3.12/3.13, Windows installer build and smoke tests PASS.
- Added shared payment navigation URL validation, Cloud job per-claim fencing, durable agent-run fencing with additive SQLite migration, and browser URL parser hardening. No production deployment or live payment was performed.


## 2026-12-28 — Verified project progress and readiness audit
- Added `docs/AUDIT_2026-12-28.md` with exact-HEAD inventory, 18-workstream progress, CI evidence and external launch gates.
- Tracked implementation scope: 29 complete, 2 partial, 23 open of 54; weighted progress 55.6%. This is not a source-line completion percentage.
- Module catalog remains 1/14 ready_local (7.1%), 12 partial and 1 disabled; public customer-data launch remains NOT READY.
- Exact HEAD `9ed3d46416229978321433375abc48a82fee1e75`: Astra, macOS and Windows installer workflows PASS; PostgreSQL/cloud integration, package smoke, demo package and dependency audit PASS.
- Recorded the 65 empty non-test Python source files for follow-up review; no production deployment, merge or live payment was performed.


## 2026-12-28 — Local source archive audit
- Downloaded and integrity-checked the sanitized source artifact for the audited commit.
- Local Python 3.13.5 full suite: 1348 passed, 20 skipped, 0 failed; compileall, module-catalog drift check and JavaScript syntax checks passed.
- Static AST inventory: 30,343 Python lines; 65 empty non-test Python files outside package initializers were flagged for follow-up, with no direct AST imports detected.



## 2026-12-28 — Secret boundary hardening and local restore drill

- PayPal, Stripe and Cloud webhook secret reads now use the validated environment secret provider; malformed control-character values fail closed before outbound requests.
- Secret redaction now replaces overlapping values longest-first and rejects a scalar string as the secret collection.
- Added regression tests for PayPal credentials/webhook IDs, Stripe credentials and overlapping redaction.
- Local full suite: 1,354 passed, 20 skipped; targeted backup/orchestration/ZIP/scheduler/security/Cloud suite: 246 passed, 19 skipped.
- SQLite and workspace ZIP restore drill passed in a clean temporary directory. Measured local SQLite backup/restore times were 0.002453 s / 0.003590 s for an 8 KiB database; this is not a production RPO/RTO guarantee.
- CI for code SHA `c57edc51e5bbd18184ec8f465f27faab6aee9142` was started; all three primary workflows were still in progress/pending at the last check.



## 2026-12-28 — Cross-tenant Cloud regression

- Added a PostgreSQL regression proving PayPal capture lookup is tenant/customer-bound and that another customer cannot see the order in their list.
- Local execution skipped because DATABASE_URL is not configured; Cloud/PostgreSQL CI must execute this test.
- Recorded two remaining Cloud gaps: rate limiting is process-local (not shared across multiple instances), and the new message API still needs PostgreSQL E2E, desktop/web UI and notification delivery.



## 2026-12-28 — Parallel orchestration regression coverage

- Added barrier-based coverage proving two independent tool-free specialist agents run concurrently and preserve stable output ordering.
- Added a regression proving the general agent is rejected from specialist parallel mode before execution.
- Confirmed existing three-role cap, task/result bounds, durable lease heartbeat and resume fencing.
- Full local suite after Cloud messaging and orchestration tests: 1,358 passed, 22 skipped; compileall, module catalog and JavaScript syntax checks passed.
- CI for code SHA 32975b0aebf4ebc0cbeeb161934829ac9f43c718 was queued/running at the last observation.



## 2026-12-28 — Shared multi-instance Cloud rate limiting

- Added an atomic PostgreSQL fixed-window rate-limit table shared across CloudStore instances.
- Separate budgets cover authentication source IP, account identity and public-lead source IP. Only SHA-256 subject fingerprints are stored; raw email/IP identifiers are not persisted.
- Existing in-process sliding-window limiters and key caps remain as a defense-in-depth layer. PostgreSQL errors fail closed. Each admission removes at most 50 inactive rows older than one day.
- Added a two-CloudStore-instance PostgreSQL regression; local execution skipped without DATABASE_URL and awaits Cloud CI.
- Full local suite: 1,362 passed, 23 skipped; compileall, module catalog and JavaScript syntax checks passed.
- CI for code SHA 0f0c3f830db5498d7f8f08904e82d8f7840e16f7 was pending at the last observation.



## 2026-12-28 — Additional final regression block

- Added PostgreSQL session-expiry/revocation and shared fixed-window rollover regressions.
- Added parallel orchestrator failure regression proving sibling workers are joined before returning and the manager lock is released for a subsequent run.
- Full local suite: 1,368 passed, 25 skipped, 0 failed; compileall, module catalog and JavaScript syntax checks passed.
- Code SHA: 5536a7a31226fa59f48225a6ea7de407b9fbaafd. Windows installer was in progress; Astra and macOS matrices were pending at the last observation. PostgreSQL tests are skipped locally without DATABASE_URL.
- Remaining external gates: latest-SHA cross-platform/Cloud CI, OS-level sandbox isolation, safe worker cancellation, owner-PC acceptance, real RPO/RTO drill and owner-provided legal/privacy inputs.


## 2026-12-28 — PostgreSQL CI UUID assertion fix
- Odczyt logów Cloud/PostgreSQL wykazał różnicę typu `uuid.UUID` vs `str` w asercji identyfikatora sesji; ścieżka produkcyjna i zapis sesji nie były uszkodzone.
- Znormalizowano obie strony porównania przez `str(...)` w teście wygaśnięcia i unieważnienia sesji.
- Poprawka testu: `77087ae21393619555cb23481f3071d322bc66fb`. Ponowne pełne CI dla wspólnego końcowego SHA pozostaje wymagane.


## 2026-12-28 — Owner acceptance package
- Added `docs/OWNER_ACCEPTANCE.md` with actionable PC acceptance, local SQLite and isolated PostgreSQL backup/restore drills, sandbox platform boundaries, legal/privacy operator inputs and a redacted acceptance report format.
- PostgreSQL Cloud CI for code SHA `6c6b98fc` passed after the UUID assertion normalization; Ubuntu Python 3.12/3.13 passed. Windows and macOS results were still running/queued at the last observation.
- No production deployment, release, public registration, customer-data intake or payment activation was performed.


## 2026-12-28 — Audyt końcowy i synchronizacja dokumentacji
- Dodano `docs/FINAL_AUDIT_2026-12-28.md` z dokładnymi wynikami testów, workflow CI, interpretacją trackera i zewnętrznymi bramkami.
- Potwierdzono lokalnie 1 368 passed / 25 skipped / 0 failed oraz compileall, module catalog, JavaScript i shell syntax PASS.
- Astra tests i Windows installer PASS na kodowym SHA d8b0059; macOS Python 3.13 PASS, Python 3.12 nadal QUEUED.
- Nie podniesiono 82,4% trackera i nie zmieniono statusu NOT READY FOR PUBLIC CUSTOMER DATA.


## 2026-12-28 — Latest CI checkpoint
- Astra tests run 52363676009: PASS across Ubuntu/Windows Python 3.12/3.13, Cloud/PostgreSQL integration, package build/smoke, dependency audit and demo artifact.
- Windows installer run 52363675980: PASS, including install/uninstall safety smoke test.
- macOS run 52363676003: Python 3.12 PASS; Python 3.13 remains queued, so the complete macOS workflow is not yet green.
- No tracker increase: 82.4% weighted checklist remains unchanged; public customer-data readiness remains NOT READY.


## 2026-12-28 — Remote model response deadline
- Added a monotonic 90-second deadline for streamed response bodies and short HTTP I/O timeouts (5 seconds; 10 seconds for connect).
- Added regression coverage for deadline expiry and isolated the fake monotonic clock from pytest/global time users.
- Scope limitation: response-body streaming is bounded; HTTP header negotiation still relies on HTTPX inactivity timeouts. This is not hard cancellation of an active request.
- Exact final HEAD `6dfc8f4` CI is pending/queued; do not mark the change validated until all required workflows complete.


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


## Tracker update — 2026-12-28 (after exact-SHA CI)
- Pierwotny tracker 18 × 3 został przeliczony po pełnym zielonym CI dla kodowego SHA `5cdac0260a8e3a48e0a6f9e58a0dd8075ffda052`: Astra tests, Cloud/PostgreSQL, Windows installer i macOS Python 3.12/3.13 PASS.
- Aktualny wynik: **46/54 ukończone, 8/54 częściowe, 0/54 otwartych = 92,6% ważonego trackera**. Metoda: `(46 + 0.5 × 8) / 54`.
- Jest to postęp pierwotnego trackera, nie produkcyjna gotowość. Nadal obowiązuje `NOT READY FOR PUBLIC CUSTOMER DATA`.
- Pozostałe bramki: Cloud desktop UI/powiadomienia, odbiór logów na realnym hostingu, ogólny FileManager TOCTOU, właścicielski backup/restore i RPO/RTO, hard cancellation/per-role budgets, OS sandbox dla niezaufanego kodu, ręczny odbiór PC, legal/privacy inputs oraz świadoma decyzja o release/deploy.
- Dokumentacyjny HEAD po aktualizacji trackera nie zmienia kodu. PR #4 pozostaje open/unmerged; master bez zmian; brak deploymentu, release i aktywacji płatności.


## Tracker correction — 2026-12-28

- Podetap 18.3 zmieniono z otwartego na częściowy: pełne CI jest już zielone na dokładnym kodowym SHA `5cdac0260a8e3a48e0a6f9e58a0dd8075ffda052`; ręczny odbiór właścicielski, backup/restore, rollback i decyzje release pozostają niezaliczone.
- Podetap 06.3 pozostaje częściowy wyłącznie z powodu braku odbioru logów na rzeczywistym hostingu; wynik CI nie zastępuje tej próby.
- Zweryfikowany licznik pierwotnego trackera 18 × 3: 46 ukończonych, 8 częściowych, 0 otwartych = 92,6% ważonego postępu. To nie jest procent gotowości produkcyjnej; status pozostaje `NOT READY FOR PUBLIC CUSTOMER DATA`.


## 2026-12-28 — Migracja do 18 pełnych etapów
- Wprowadzono nowy tracker 18 kompletnych etapów w `docs/WORKSTREAMS_18.md`; dawny tracker 54 podetapów zachowano bez zmian w `docs/WORKSTREAMS_18_ARCHIVE_54.md`.
- Nowy tracker rozdziela status implementacji od testów i odbiorów zewnętrznych. Nie wyliczono nowego procentu, ponieważ brak zatwierdzonego modelu wag dla 18 zakresów o różnej wielkości.
- Wstępny audyt katalogu modułów nadal wskazuje 1 moduł `ready_local`, 12 `partial` i 1 `disabled`. Publiczne dane klientów pozostają NOT READY.
- Wszystkie 18 etapów zostały sklasyfikowane; żaden nie jest COMPLETE. Etap 17 ma status TESTED wyłącznie w granicach udokumentowanego CI dla kodowego SHA `5cdac0260a8e3a48e0a6f9e58a0dd8075ffda052`.
- PR #4 pozostaje otwarty i niescalony; master bez zmian; brak deploy/release/płatności. Kolejny krok: ponownie pobrać dokładny branch HEAD, odczytać wszystkie workflow dla kodu i kontynuować implementację braków poza dokumentacją.


## 2026-12-28
- Added authenticated Astra Cloud order message retrieval and sending to the PC client, including UUID/body validation, CSRF handling, bounded thread rendering and explicit send action.
- Added regression coverage for success, authorization/session errors, rate limiting, invalid input and malformed responses. CI is pending for the exact checkpoint; browser messaging and notifications remain outstanding.


## 2026-12-28
- Astra Cloud desktop now supports manually reading and sending order-thread messages. Message history is bounded to the newest 100 entries and rendered chronologically; malformed JSON envelopes and NUL-containing bodies are rejected.
- Added PostgreSQL coverage for the bounded chronological window and focused Cloud client tests in CI. CI must pass on the consolidated final checkpoint before this work is considered tested.


## 2026-12-28
- Added authenticated Cloud order conversations to the browser customer panel, with lazy thread loading, manual refresh, safe text-only rendering and explicit CSRF-protected message submission.
- Desktop Cloud messaging remains available with a scrollable thread view and explicit send action. Notifications and older-message pagination remain outstanding.


## 2026-12-28
- Added a PostgreSQL composite index for bounded Cloud message-thread reads and regression coverage for index presence and newest-100 chronological retrieval.


## 2026-12-28
- Added a shared per-user rate limit for Cloud message-thread reads (120/minute), failing closed if the shared limiter is unavailable; covered the HTTP 429 path with a regression test.


## 2026-12-29 — Wznowienie audytu całego projektu
- Zaktualizowano tracker 18 etapów o wyniki CI dla dokładnego HEAD `c87c2b1d7b68d504a5ddcf7fdf3c4d5b397a607b` oraz lokalną weryfikację pobranego source bundle: 1398 passed, 27 skipped, 0 failed.
- Potwierdzono Astra tests, Windows installer i macOS PR matrix; lokalne pominięcia obejmują testy wymagające DATABASE_URL i testy Windows-only. Etapy 17/18 pozostają otwarte z powodu brakujących pomiarów, E2E, odbioru PC, restore/RPO/RTO oraz bramek prawnych i operacyjnych.


## 2026-12-29 — SQLite resource lifecycle hardening
- AgentRunStore now wraps every database operation in a transaction context that explicitly closes its SQLite connection, preventing leaked file handles under repeated orchestration.
- Added a regression test that verifies the connection is unusable after the context exits.
- Updated SQLite test helpers to close connections explicitly; the complete local suite passes with ResourceWarning promoted to errors (1,399 passed, 27 skipped).


## 2026-12-29 — CI checkpoint: SQLite resource lifecycle fix
- Code commit `741b7b6ab29b04924aed4581c41c5c127f5aae9f` closes AgentRunStore connections explicitly and removes unclosed SQLite handles from test helpers.
- Local verification for the exact changed source tree: 1,399 passed, 27 skipped, 0 failed with ResourceWarning promoted to errors; compileall, JavaScript syntax, module catalog and stage tracker checks passed.
- This entry is a documentation checkpoint intended to place the tested source tree under a GitHub Actions push event; CI results must still be verified for the resulting branch HEAD.


## 2026-12-29 — Verification boundary after SQLite fix
- Recorded the local result (1,399 passed, 27 skipped, zero ResourceWarnings) for source commits `741b7b6` and `25e482e`.
- No GitHub Actions push or pull-request runs were returned for those commits. The available GitHub connection does not expose workflow dispatch, so CI on the changed code remains an explicit verification blocker; the earlier `c87c2b1` CI result is not reused as evidence.


## 2026-12-29 — SQLite fix CI validation
- Fixed the missing `contextlib.closing` import found by the first Ubuntu CI run; the regression was limited to two test functions in `tests/test_automation_business_budget.py`.
- Re-ran CI on code checkpoint `a0548c8`: Astra tests passed on Ubuntu and Windows with Python 3.12/3.13, PostgreSQL Cloud integration passed, demo product generation passed, and Windows installer verification/build/smoke test passed. macOS Python 3.12 passed; macOS Python 3.13 remains queued.
- Re-tested the exact source bundle locally: 1,399 passed, 27 skipped, zero ResourceWarnings.


## 2026-12-29 — Master autonomous completion protocol
- Added `docs/MASTER_AUTONOMOUS_COMPLETION_PROMPT.md` as the active execution contract for the full 18-stage completion effort.
- The protocol preserves the PC-first/local-first constraints, work-branch-only rule, evidence-based stage statuses, exact-SHA CI verification, and owner approval boundaries. It explicitly requires implementation work to continue beyond documentation and planning.


## 2026-12-29 — Enforce evidence for COMPLETE stages
- The 18-stage tracker validator now rejects COMPLETE unless implementation, integration, tests, security, documentation, a valid 40-character CI commit SHA, and owner/explicit scope acceptance are recorded.
- Added regression tests for missing evidence, malformed CI SHA, and a valid fully evidenced COMPLETE stage.


## 2026-12-29 — Managed process termination hardening
- Validate one-time approval tokens before looking up a process and fail closed with sanitized errors if the approval callback raises or does not return the exact boolean True.
- Revalidate process creation time, running state, protected-system name and current-user ownership after approval and immediately before graceful termination.
- Added regressions for invalid tokens, approval callback failure, owner changes and protected-process identity changes during the approval window.
- Local verification on the source bundle based on da3f8e4: 1,409 passed, 27 skipped, 0 failed with ResourceWarning promoted to errors. The new commit still requires exact-SHA GitHub CI.


## 2026-12-29 — Block forced process termination on Windows
- Identified that `psutil.Process.terminate()` maps to Windows `TerminateProcess`, which force-kills rather than gracefully closes a process.
- Windows process termination now fails closed before process lookup or approval; process listing and inspection remain available.
- Added a regression test and documented the requirements for a future handle-bound `WM_CLOSE` implementation.


## 2026-12-29 — Autonomous code-only completion protocol
- Added `docs/MASTER_CODE_COMPLETION_PROMPT.md` defining the full autonomous code scope, owner-gated exclusions, evidence requirements and separate completion metrics.
- The prompt is an execution contract, not evidence that the project or any stage is complete.


## 2026-12-29 — Evidence-based code completion register
- Added `docs/CODE_COMPLETION_REGISTER.md` as the initial inventory of 14 product modules, their documented gaps and owner-gated tasks.
- The 50% value is explicitly only a simple module-readiness proxy (1 ready_local, 12 partial, 1 disabled); the evidence-backed autonomous code-completion percentage remains unmeasured until requirements are decomposed, weighted and verified.


## 2026-12-30 — Windows filesystem boundary clarified
- Updated `docs/SECURITY.md` and the `FileManager` class documentation to distinguish POSIX descriptor-relative protections from the Windows path-based fallback.
- Explicitly recorded the remaining Windows TOCTOU exposure; this documentation change does not fix the race and does not claim Windows filesystem operations are safe against concurrent local path replacement.
- Confirmed the Windows process-termination block remains intentional: `psutil.Process.terminate()` maps to forced termination on Windows.
- The full local test run against the sanitized source archive for `6f868ff` exceeded the 300-second execution limit after approximately 55% progress. No complete-suite result is claimed. The exact-SHA CI for `6f868ff` passed on Linux/Windows Python 3.12/3.13, macOS and the Windows installer; new documentation commits require their own CI evidence.

## 2026-12-30 — Portable FileManager fallback regression tests
- Added cross-platform tests for the path-based fallback's bounded nested I/O and static symlink rejection.
- Local targeted verification: `tests/test_tools.py` — 36 passed on Python 3.13.
- These tests do not establish TOCTOU resistance; the Windows concurrent path-replacement limitation remains open.
- CI for the test commit is pending; no cross-platform PASS is claimed until the exact commit completes all required workflows.

## 2026-12-30 — Scheduler mutation identifier validation
- Applied canonical UUID validation consistently to `set_enabled()` and `retry_job()`, matching the other scheduler management methods.
- Added regression tests for malformed identifiers and valid-but-missing UUIDs.
- GitHub Actions for the resulting branch HEAD are pending; no test result is claimed before completion.
- Verification: scheduler tests 48 passed; automation/budget/backup tests 104 passed; orchestration/tools/path-guard tests 86 passed, 1 skipped; compileall and both project validators passed. Full local suite collected 1,439 tests but timed out after approximately 70% at the 300-second limit, so no local full-suite PASS is claimed.
- GitHub Actions for code SHA `5b225cf` passed the configured Ubuntu/Windows Python matrix, Cloud integration and demo package. The subsequent docs-only HEAD requires its own CI result.


## 2027-01-02 — Wznowienie audytu na dokładnym HEAD i potwierdzenie CI
- Repozytorium: `Shvvit/ai-agent`; gałąź: `work/pc-first-no-model`; HEAD wejściowy: `dc78404195f5302304a2616a7cdc932741cefe45`; PR #4 pozostaje otwarty i niescalony.
- GitHub Actions dla dokładnego SHA `dc78404195f5302304a2616a7cdc932741cefe45`: Astra tests push run `53207674558` — PASS; Astra Windows installer push run `53207674530` — PASS; Astra macOS compatibility push run `53207674613` — PASS. Dla PR: Astra tests `53207677174`, Windows installer `53207677075`, macOS compatibility `53207677184` — wszystkie completed/success.
- Weryfikacja obejmuje aktualny commit, a nie starsze checkpointy zapisane w historycznych sekcjach tego dokumentu. Nie pobrano ani nie uruchomiono lokalnego source bundle w tej sesji; lokalny pełny test suite ma status NOT RUN.
- Audyt kodu potwierdza nadal otwarte wysokiego priorytetu: Windows FileManager fallback jest ścieżkowy i podatny na TOCTOU przy współbieżnej podmianie komponentu; izolacja OS Windows/macOS nie jest równoważna sandboxowi Linux; pełne browser/desktop E2E, adversarial i pomiary wydajności nadal nie są potwierdzone.
- Katalog projektu nadal nie daje wiarygodnego ważonego procentu kodu. Nie wyliczono arbitralnego procentu z 14 modułów, plików, commitów ani liczby testów.
- Nie wykonano merge, deploy, release, aktywacji usług, płatności ani kontaktu z klientami.


## 2027-01-02 — Windows FileManager handle-based TOCTOU hardening
- Replaced the general Windows path-based FileManager fallback with WindowsWorkspaceAccess.
- Workspace directory components are pinned with native handles opened without delete-sharing; each component is checked for reparse points and final-path identity.
- Bounded reads use no-follow file handles, deny concurrent write/delete sharing, reject devices and multiply-linked files, and verify identity/size/last-write metadata before and after reading.
- Writes create a temporary file in the pinned parent and atomically rename it using SetFileInformationByHandle(FileRenameInfo) relative to the parent handle. Failed writes request deletion of the temporary file.
- Added Windows-only regressions for pinned-directory rename, parent/leaf reparse points and hard links. Full tests have not yet been run; exact-SHA cross-platform CI is required before marking the change verified.


## 2027-01-02 — Windows FileRenameInfo compatibility correction
- Initial Windows CI found ERROR_INVALID_PARAMETER (87) for the relative-name/non-NULL-RootDirectory form.
- Changed the handle-based rename to use RootDirectory=NULL and an absolute extended destination path while all parent directory handles remain pinned without delete-sharing.
- The rename still operates on the open temporary file handle and replaces the target entry rather than following a target symlink. Exact-SHA CI is required to verify the corrected call.


## 2027-01-02 — POSIX test isolation correction
- Removed accidental WindowsWorkspaceAccess construction from the POSIX symlink-leaf regression; Windows-specific reparse/hard-link coverage remains in Windows-only tests.
- Exact-SHA cross-platform CI for commit `a2045f235549abff4b518207682f62acd3ea62b3` is pending; no verification claim is made until all required workflows pass.


## 2027-01-02 — Memory retention policy
- Fixed the distinction between an omitted `ttl_seconds` argument (use configured policy) and explicit `ttl_seconds=None` (keep this entry indefinitely).
- Added regression coverage for default, per-kind and explicit per-entry retention behavior. Final verification is deferred to the consolidated test phase.


## 2027-01-02 — Memory and budget hardening
- Memory retention now distinguishes an omitted TTL (use configured policy) from explicit `None` (keep the entry indefinitely).
- Budget settlement rejects actual costs outside the supported ledger range before mutating reservations, preventing unrepresentable SQLite integer values.
- Added regression tests; full verification is deferred to the consolidated final test phase.


## 2027-01-02 — Model budget overrun visibility
- `/budget` now exposes `over_budget_pln` when actual provider settlement exceeds the configured monthly local limit.
- Added regression coverage; this is observability, not a provider-side billing cap.


## 2027-01-02 — Event journal corruption handling
- Event journal startup now fails closed and closes its SQLite handle when persisted JSON is excessively nested and raises `RecursionError`.
- Added regression coverage for corrupted/deeply nested journal payloads.


## 2027-01-02 — Budget database connection cleanup
- Ensured SQLite connections close even when busy-timeout setup or `BEGIN IMMEDIATE` fails during transaction startup.
- Added regression coverage for connection cleanup after a simulated database-lock error.


## 2027-01-02 — SQLite connection lifecycle hardening
- Moved SQLite PRAGMA and transaction startup into guarded cleanup scopes across audit, CRM, treasury, scheduler, finance, payment-control, analytics and workspace stores.
- Notification store now closes its connection when transaction startup fails.
- Added cross-store regression coverage for setup/lock failures and documented the storage contract.


## 2027-01-02 — Complete SQLite setup cleanup sweep
- Extended guarded SQLite setup/cleanup to the project store, local order-intake store and execution gate.
- Expanded cross-store failure-injection regression coverage to 15 storage paths.


## 2027-01-02 — TaskStore SQLite cleanup
- Guarded TaskStore row-factory and PRAGMA setup so transaction initialization failures still close the SQLite connection.
- Added TaskStore to the cross-store failure-injection regression matrix.


## 2027-01-02 — EventBus journal setup cleanup
- EventBus now owns the SQLite handle immediately after opening it, ensuring PRAGMA/schema/history initialization failures close the connection and return a sanitized error.
- Added regression coverage for journal setup failure and deep persisted JSON.


## 2027-01-02
- Naprawiono możliwość gubienia powiadomień, gdy liczba nowych zamówień między pollami przekraczała limit 500. Dodano trwały kursor keyset i test dużego burstu.
- Poprawiono arytmetykę opisu rejestru wymagań: 41 VERIFIED / 59 pozostałych punktów.

- Dodano indeks SQLite `(created_at, id)` dla keyset pagination powiadomień oraz test trwałości kursora po restarcie.

- Dodano bezpieczną migrację istniejących baz powiadomień bez kursora: historyczne zamówienia są seedowane bez ponownego alertowania, a nowe pozostają dostarczalne.
