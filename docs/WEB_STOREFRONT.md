# Astra Web — sklep i konfigurator usług

## Cel

Publiczna witryna Astry ma prezentować usługi cyfrowe i prowadzić klienta przez formularz dopasowany do wybranej usługi. Konfigurator ma pytać o zakres, pokazywać przykładowe style i umożliwiać wskazanie inspiracji graficznej.

## Obecna implementacja

W `apps/web/` znajduje się responsywny, statyczny prototyp:
- katalog: strona internetowa, aplikacja webowa, automatyzacja;
- odrębne pytania i warianty zależne od kategorii (podstrony/funkcje dla stron, użytkownicy/przepływ dla aplikacji, używane narzędzia/wyzwalacz dla automatyzacji);
- cztery style podglądu: nowoczesny, elegancki, odważny i przyjazny;
- lokalny podgląd pliku PNG/JPEG/WebP do 5 MiB; plik nie opuszcza przeglądarki;
- orientacyjne widełki cenowe zależne od usługi, wariantu i złożoności (prosty, standardowy, zaawansowany); serwer ponownie wylicza i zapisuje przedział, aby nie ufać wyłącznie kalkulacji w przeglądarce;
- walidacja podstawowych pól kontaktowych;
- układ mobilny, semantyczne sekcje i ograniczenie animacji dla `prefers-reduced-motion`.

## Granice prototypu

- Formularz wysyła wyłącznie dane tekstowe zapytania do lokalnego endpointu same-origin, który zapisuje je w SQLite. W publicznej wersji potrzebny będzie niezależny, zabezpieczony backend. Formularz nie przyjmuje płatności.
- Ceny są przykładowymi widełkami, nie ofertą handlową ani gwarantowaną wyceną.
- Zdjęcie jest wyłącznie lokalnym podglądem; nie jest przesyłane.
- Nie ma jeszcze kont klientów, publicznego panelu administracyjnego, powiadomień ani integracji płatniczych.
- Zewnętrzny font Google jest opcjonalnym zasobem wizualnym; systemowy font pozostaje fallbackiem.

## Docelowa architektura 24/7

- Statyczny frontend może być hostowany na niedrogim hostingu CDN.
- API i kolejka zadań muszą działać na niezależnym serwerze, nie na komputerze użytkownika.
- Dane klientów i pliki muszą być przechowywane po stronie serwera z kontrolą dostępu, limitami, retencją i kopią zapasową.
- Zamówienia wymagają walidacji serwerowej, ochrony przed spamem, ograniczeń rozmiaru uploadu, skanowania plików, bezpiecznego uwierzytelniania panelu i audytu.
- Płatności, zakup domen, hosting klientów i wdrożenia produkcyjne pozostają wyłączone do czasu osobnej zgody.
- Komputer użytkownika jest klientem desktopowym łączącym się z usługą chmurową; wyłączenie PC nie może zatrzymywać publicznej witryny ani workerów chmurowych.

## Weryfikacja

Testy `tests/test_web_storefront.py` sprawdzają obecność zasobów, usług, stylów, responsywności, ograniczenia uploadu i brak wywołań sieciowych z formularza demonstracyjnego. Nie zastępują testów przeglądarkowych, dostępności, bezpieczeństwa backendu ani testów wdrożenia.
