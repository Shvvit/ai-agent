# Stage 2 — zakres i kryteria odbioru

## Cel

Rozbudować fundament Astry do lokalnego, użytecznego środowiska do przyjmowania zapytań, przygotowania ofert, pracy z leadami i tworzenia pierwszych produktów cyfrowych. Projekt pozostaje PC-first i bezpłatny na etapie budowy.

## Zakres realizowany

- Sklep-konfigurator z kategoriami: strony internetowe, aplikacje webowe, automatyzacje.
- Pytania zależne od kategorii: podstrony/funkcje, role użytkowników/przepływ, narzędzia/wyzwalacz.
- Cztery style podglądu i opcjonalne wysłanie pliku inspiracji do prywatnego katalogu lokalnego.
- Orientacyjna wycena zależna od wariantu i złożoności; serwer przelicza ją ponownie.
- Wspólny lokalny serwer WSGI dla statycznego sklepu i API same-origin.
- SQLite dla zapytań, walidacja wejścia, limity rozmiaru, ochrona Origin, throttling i brak publicznego odczytu zamówień.
- Aplikacja desktopowa: lista zapytań, konwersja do CRM, etapy zapytania, rejestrowanie źródeł leadów, edycja statusu i notatek CRM, zadania leadów z terminami, historia aktywności, osobne widoki projektów i klientów, lokalny podgląd sklepu startowany z UI.
- Ręczne dodawanie leadów oraz import ręcznie zebranych danych firm z ograniczonego CSV z deduplikacją, trwała historia aktywności leadów, zadania CRM z terminami i lokalne szkice kontaktu/ofert. Żadne wiadomości nie są wysyłane.
- Generator statycznych stron w czterech motywach, kontrola HTML, manifest SHA-256 i paczka ZIP do przekazania.
- Deterministyczna automatyzacja raportów CSV, harmonogramowana workerem, bez modelu, shella i sieci.
- Rejestr projektów z osobnymi katalogami workspace i widok Klienci oparty na wygranych leadach CRM.
- Rozbudowane testy regresji, bezpieczeństwa wejścia, API, generatora, pakietowania oraz kopii zapasowych prywatnych plików referencyjnych.

## Ograniczenia świadome

- Serwer jest lokalny i domyślnie nasłuchuje wyłącznie na `127.0.0.1`. Nie jest to hosting publiczny ani usługa 24/7.
- Nie wykonujemy deployu, nie kupujemy domeny/hostingu i nie tworzymy płatnych kont.
- Brak produkcyjnego logowania klientów i administratorów, publicznego panelu zamówień oraz multi-tenant isolation.
- Referencyjne zdjęcia PNG/JPEG/WebP do 5 MiB są zapisywane lokalnie poza statycznym web root; nie ma publicznego odczytu ani skanowania antywirusowego.
- Brak płatności, automatycznych e-maili, automatycznego scrapingu, masowego kontaktu i automatycznej publikacji.
- Generator tworzy bezpieczne statyczne strony/landing pages; nie jest jeszcze pełnym generatorem aplikacji full-stack z bazą, logowaniem i backendem.
- Publiczne uruchomienie wymaga odrębnego projektu bezpieczeństwa: TLS, uwierzytelnianie, retencja/usuwanie danych, kopie zapasowe, monitoring, ochrona przed nadużyciami i przegląd prawny prywatności.

## Warunki zakończenia etapu

1. Cały zakres implementacji na wspólnej gałęzi roboczej.
2. Pełny zestaw testów po zakończeniu implementacji: jednostkowe, integracyjne, regresji, walidacji błędów, bezpieczeństwa i kompatybilności.
3. CI dla wspieranych wersji Python i systemów zakończone sukcesem; Node syntax check; wheel/sdist smoke test; dependency audit.
4. Weryfikacja statyczna i ręczna: uruchomienie lokalnego serwera, przejście formularza, zapis i odczyt zapytania w desktopie, konwersja do CRM, szkic oferty/kontaktu, wygenerowanie i kontrola paczki, uruchomienie lokalnego raportu CSV bez AI.
5. Testy kopii zapasowych: spójny snapshot SQLite, ZIP prywatnych uploadów, kontrola CRC i ścieżek archiwum, odrzucanie symlinków/plików specjalnych, limity liczby i rozmiaru plików oraz atomowa publikacja kopii.
6. Testy historii CRM: utworzenie leada, zmiana statusu/notatek, zdarzenia oferty/szkicu kontaktu/konwersji zamówienia/zadań, limity, walidacja i brak sierocych zdarzeń; przejścia zadań i normalizacja terminów UTC.
7. Testy bezpieczeństwa: ograniczenia CSV, deduplikacja leadów, IPv4/IPv6 loopback-only bind lokalnego sklepu, port conflict, path traversal, XSS/HTML escaping, walidacja URL, rate limit, limity payloadu, brak publicznego endpointu odczytu zamówień/plików, walidacja sygnatur obrazów, limity uploadu, brak niezamierzonych połączeń zewnętrznych.
8. Testy zasobów: paczka przekazania poniżej 2 MiB oraz test obciążeniowy 100 zapytań z odrębnych adresów loopback; limit CI 20 s i 64 MiB alokacji śledzonych przez tracemalloc. To test regresji/smoke, nie deklaracja wydajności produkcyjnej.
9. Aktualizacja dokumentacji i raport z dowodami. Nieukończone lub niemożliwe do sprawdzenia elementy pozostają jawnie oznaczone.

## Pozyskiwanie klientów

Pierwsze leady pozyskujemy bez kosztów: ręcznie przeglądane publiczne strony lokalnych firm, polecenia, społeczności, zapytania na platformach zleceń i własne demo. Astra przechowuje źródło i pomaga przygotować spersonalizowany szkic. Weryfikacja legalności kontaktu i samo wysłanie pozostają po stronie operatora.
