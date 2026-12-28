# Astra — odbiór właścicielski i bramki uruchomienia

Ten dokument oddziela zadania, które można zweryfikować w CI, od czynności wymagających rzeczywistego komputera, konta operatora lub decyzji właściciela. Nie oznacza zgody na wdrożenie, płatności, wysyłanie wiadomości ani przyjmowanie danych klientów.

## 1. Odbiór na komputerze właściciela

Wykonaj na docelowym komputerze po pobraniu gałęzi `work/pc-first-no-model`:

1. Zapisz wersję systemu, architekturę CPU, wersję Pythona i wolne miejsce na dysku.
2. Utwórz kopię istniejącego katalogu danych przed pierwszym uruchomieniem nowej wersji.
3. Zainstaluj aplikację zgodnie z `README.md` i sprawdź, czy instalator nie wymaga uprawnień administratora bez uzasadnienia.
4. Uruchom testy: `python -m pytest -q`.
5. Uruchom kontrolę katalogu modułów: `python scripts/check_module_catalog.py`.
6. Uruchom CLI i desktop, jeśli są zainstalowane; sprawdź `astra --help`, `astra doctor` (jeśli polecenie jest dostępne) i podstawowy przepływ tworzenia lokalnego zadania.
7. Zweryfikuj, że lokalny serwer developerski nasłuchuje wyłącznie na loopback i że rejestracja publiczna pozostaje wyłączona.
8. Sprawdź logi pod kątem sekretów, pełnych tokenów, danych osobowych i tracebacków zawierających poufne wartości.

Zapisz wynik, datę, system operacyjny, wersję aplikacji, SHA commita, błędy oraz czas wykonania. Nie dołączaj sekretów ani danych klientów do raportu.

## 2. Próba kopii i odtworzenia lokalnej bazy

Automatyczne testy jednostkowe nie zastępują próby na docelowym komputerze. Na kopii testowej:

1. Zamknij wszystkie procesy Astra, które mogą mieć otwartą bazę SQLite.
2. Utwórz testową bazę z niepoufnymi rekordami testowymi.
3. Wykonaj kopię przez `storage.backup.create_backup` lub odpowiedni interfejs CLI, jeśli jest dostępny.
4. Sprawdź kopię przez `PRAGMA integrity_check`.
5. Odtwórz kopię do osobnego, tymczasowego pliku bazy — nigdy nad aktywną bazą produkcyjną.
6. Porównaj liczbę rekordów i wybrane sumy kontrolne; sprawdź, czy aplikacja może otworzyć odtworzoną bazę.
7. Zmierz RPO (maksymalna utrata danych w czasie) i RTO (czas od rozpoczęcia odtworzenia do potwierdzenia działania).
8. Zachowaj wynik testu, ale nie przesyłaj plików bazy zawierających dane osobowe.

## 3. Próba kopii PostgreSQL / Cloud

Cloud nie jest zatwierdzony do danych klientów. Próba wymaga osobnej, nieprodukcyjnej bazy i uprawnionego operatora:

- Użyj dedykowanej testowej bazy PostgreSQL, nie bazy produkcyjnej ani bazy zawierającej prawdziwe dane klientów.
- Wykonaj `scripts/cloud-backup.sh` z poprawnym `DATABASE_URL`.
- Zweryfikuj archiwum przez `pg_restore --list` i plik SHA-256.
- Odtwarzaj wyłącznie do oddzielnej, pustej bazy testowej; skrypt `scripts/cloud-restore.sh` wymaga jawnego potwierdzenia nazwy bazy i zmiennej `ASTRA_RESTORE_CONFIRM=RESTORE:<nazwa>`.
- Po odtworzeniu wykonaj testy schematu, liczby rekordów i przepływów aplikacji.
- Zapisz RPO/RTO, wersję PostgreSQL i wynik. Usuń testową bazę zgodnie z polityką operatora.

Nie uruchamiaj destrukcyjnego restore na bazie produkcyjnej. Nie wklejaj `DATABASE_URL`, haseł ani dumpów do czatu lub repozytorium.

## 4. Sandbox i granice wykonania kodu

- Wspierany executor wymaga Linux, bubblewrap i prlimit; na innych systemach odmawia wykonania. To zamierzone zachowanie fail-closed.
- Windows/macOS nie mają obecnie równoważnej, zweryfikowanej izolacji OS. Nie uruchamiaj w nich niezaufanego kodu klienta.
- Nie traktuj katalogu roboczego, walidacji ścieżek ani approval token jako zamiennika izolacji jądra.
- Przed użyciem na niezaufanym kodzie wymagany jest osobny projekt izolacji dla docelowego OS (m.in. namespace/job object, polityka sieciowa, limity CPU/RAM/procesów, testy ucieczki i testy TOCTOU).
- Anulowanie wątków Pythona nie jest bezpieczne. Zadania wymagające twardego timeoutu muszą działać w osobnym, nadzorowanym procesie/workerze.

## 5. Dane operatora i zgodność

Przed publiczną rejestracją właściciel musi dostarczyć i zatwierdzić:
- prawdziwą nazwę administratora danych i dane kontaktowe;
- właściwą formę prawną, kraj działalności i wymagane adresy;
- cele i podstawy przetwarzania, odbiorców/podwykonawców oraz transfery danych;
- okresy retencji dla kont, leadów, wiadomości, logów i kopii zapasowych;
- procedurę realizacji praw osób i obsługi incydentów;
- regulamin, politykę prywatności i zasady reklamacji/zwrotów właściwe dla faktycznego modelu działalności;
- potwierdzenie, kto ma dostęp do danych i jak jest on odbierany.

Nie wpisuj fikcyjnych danych, nie publikuj dokumentów z placeholderami i nie zbieraj prawdziwych danych klientów przed zakończeniem tej kontroli. Dokument jest checklistą techniczną, nie poradą prawną.

## 6. Bramki, których nie wolno uznać za zaliczone automatycznie

- [ ] Odbiór aplikacji na docelowym komputerze właściciela.
- [ ] Lokalna próba backup/restore na kopii testowej oraz zmierzone RPO/RTO.
- [ ] PostgreSQL backup/restore w odrębnej bazie testowej oraz zmierzone RPO/RTO.
- [ ] Zatwierdzona izolacja OS dla platformy, na której miałby być uruchamiany niezaufany kod.
- [ ] Zatwierdzone dane administratora, polityka prywatności, regulamin, retencja i procedury.
- [ ] Osobna, świadoma decyzja właściciela o wdrożeniu, publikacji, aktywacji płatności i publicznej rejestracji.

## 7. Raport odbioru

Wynik powinien zawierać: SHA commita, OS/architekturę, wersje narzędzi, wykonane komendy, PASS/FAIL/SKIP, czas testów, RPO/RTO, ograniczenia i osobę zatwierdzającą. Usuń sekrety i dane klientów przed udostępnieniem raportu.
