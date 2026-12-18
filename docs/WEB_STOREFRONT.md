# Astra Web — sklep i konfigurator usług

## Cel

Publiczna witryna Astry ma prezentować usługi cyfrowe i prowadzić klienta przez formularz dopasowany do wybranej usługi. Konfigurator ma pytać o zakres, pokazywać przykładowe style i umożliwiać wskazanie inspiracji graficznej.

## Obecna implementacja

W `apps/web/` znajduje się responsywny, lokalny storefront obsługiwany przez wspólny serwer WSGI:
- katalog: strona internetowa, aplikacja webowa, automatyzacja;
- odrębne pytania i warianty zależne od kategorii (podstrony/funkcje dla stron, użytkownicy/przepływ dla aplikacji, używane narzędzia/wyzwalacz dla automatyzacji);
- cztery style podglądu: nowoczesny, elegancki, odważny i przyjazny;
- podgląd pliku PNG/JPEG/WebP do 5 MiB i wysłanie go do prywatnego katalogu lokalnego API; plik nie jest publicznie serwowany;
- orientacyjne widełki cenowe zależne od usługi, wariantu i złożoności (prosty, standardowy, zaawansowany); serwer ponownie wylicza i zapisuje przedział, aby nie ufać wyłącznie kalkulacji w przeglądarce;
- walidacja podstawowych pól kontaktowych;
- układ mobilny, semantyczne sekcje i ograniczenie animacji dla `prefers-reduced-motion`.

## Granice obecnej wersji

- Formularz wysyła dane tekstowe do lokalnego endpointu same-origin i opcjonalnie osobny plik referencyjny. Zapytania trafiają do SQLite, a obrazy do prywatnego katalogu poza statycznym web root. Formularz nie przyjmuje płatności.
- Ceny są przykładowymi widełkami, nie ofertą handlową ani gwarantowaną wyceną.
- Plik referencyjny jest sprawdzany pod kątem typu, sygnatury i limitu rozmiaru; nie ma publicznego endpointu odczytu ani skanowania antywirusowego.
- Nie ma jeszcze kont klientów, publicznego panelu administracyjnego, powiadomień ani integracji płatniczych.
- Frontend nie wymaga zewnętrznych fontów, skryptów ani trackerów; używa fontów systemowych.

## Docelowa architektura 24/7

- Statyczny frontend może być hostowany na hostingu CDN, ale obecna implementacja jest lokalna.
- API i kolejka zadań muszą działać na niezależnym serwerze, nie na komputerze użytkownika.
- Dane klientów i pliki muszą być przechowywane po stronie serwera z kontrolą dostępu, limitami, retencją i kopią zapasową.
- Zamówienia wymagają walidacji serwerowej, ochrony przed spamem, ograniczeń rozmiaru uploadu, skanowania plików, bezpiecznego uwierzytelniania panelu i audytu.
- Płatności, zakup domen, hosting klientów i wdrożenia produkcyjne pozostają wyłączone do czasu osobnej zgody.
- Komputer użytkownika jest klientem desktopowym łączącym się z usługą chmurową; wyłączenie PC nie może zatrzymywać publicznej witryny ani workerów chmurowych.

## Weryfikacja

Testy `tests/test_web_storefront.py` sprawdzają obecność zasobów, usług, stylów, responsywności, wysyłanie zapytania i opcjonalnego pliku do same-origin API oraz brak wymaganych zewnętrznych zasobów. Nie zastępują testów przeglądarkowych, dostępności, bezpieczeństwa backendu ani testów wdrożenia.


## Stage 4 cloud integration note
The cloud configurator requires a customer account and submits to the authenticated cloud order API. The browser redirects unauthenticated customers to `/panel/` and returns them to the configurator after login. The reference image is only a local browser preview and is not uploaded; cloud file storage is not implemented. The previous local order API remains for local desktop development only.


## Public and cloud landing pages
`web/index.html` remains compatible with the currently hosted static site and does not link to routes that require a backend. The cloud WSGI service serves `web/cloud-index.html` at its root, where the customer panel and order configurator are available on the same origin. Do not point the existing Static Site at backend routes until the new Web Service has been deployed and an explicit cutover is approved.
