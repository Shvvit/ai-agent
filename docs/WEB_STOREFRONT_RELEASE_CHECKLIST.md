# Astra Web — checklista przed uruchomieniem produkcyjnym

Ta lista jest bramką wdrożeniową. Prototyp statyczny nie może być przedstawiany jako aktywny sklep ani całodobowa usługa.

## Hosting i dostępność
- [ ] Wybrać hosting statycznego frontendu i niezależny hosting API/workerów.
- [ ] Potwierdzić miesięczny koszt, limity transferu, storage, backupów i egress.
- [ ] Ustawić własną domenę po akceptacji zakupu oraz HTTPS.
- [ ] Skonfigurować health checks, monitoring dostępności i alerty.
- [ ] Potwierdzić, że publiczna witryna i kolejka zadań działają przy wyłączonym komputerze użytkownika.

## Zamówienia i dane klientów
- [ ] Zdefiniować minimalny zakres danych i okres retencji.
- [ ] Opublikować politykę prywatności i prawidłową podstawę kontaktu.
- [ ] Dodać walidację po stronie serwera, limity częstotliwości i ochronę antyspamową.
- [ ] Zaimplementować bezpieczny upload z limitami typu/rozmiaru, losowymi nazwami i skanowaniem.
- [ ] Oddzielić publiczne endpointy od panelu administracyjnego; wdrożyć MFA i role.
- [ ] Dodać audyt, kopie zapasowe, test odtworzenia i procedurę usuwania danych.

## Płatności i koszty
- [ ] Nie przechowywać danych kart płatniczych; użyć zewnętrznego operatora dopiero po osobnej akceptacji.
- [ ] Pokazywać klientowi zakres, cenę, podatki i warunki przed zakupem.
- [ ] Ustawić limity kosztów infrastruktury i alerty; brak automatycznych doładowań.
- [ ] Domena, hosting klienta, płatne integracje i wdrożenia wymagają osobnej akceptacji.

## Jakość i bezpieczeństwo
- [ ] Testy przeglądarkowe na desktopie i telefonie, dostępność klawiaturą i czytnikiem.
- [ ] Testy XSS, CSRF, SSRF, SQL injection, uploadu, autoryzacji i rate limiting.
- [ ] Testy obciążeniowe, awarii bazy, restartu workera i ponawiania zadań.
- [ ] Weryfikacja logów pod kątem sekretów i danych osobowych.
- [ ] Plan rollbacku i odtworzenia po awarii.

## Ograniczenia obecnego prototypu

Do czasu odhaczenia wymaganych punktów formularz pozostaje demonstracyjny: nie wysyła zapytań, nie zapisuje danych i nie przyjmuje płatności. Sam statyczny frontend może być hostowany niezależnie od PC, ale nie realizuje jeszcze zamówień ani zadań agenta.
