# Astra AI — roadmapa „Miasto”

Status: plan realizacji jednego dużego etapu; nie oznacza ukończenia żadnego z poniższych obszarów.

Punkt odniesienia i aktualne statusy: [`MODULE_CATALOG.md`](MODULE_CATALOG.md). Zasady: jedna gałąź `work/pc-first-no-model`, `master` nietknięty, PC-first/local-first, zero lokalnego inference, brak płatnych usług i brak produkcyjnego wdrożenia bez osobnej zgody.

## Zakres docelowy

1. **Astra Core** — wspólne kontrakty modułów, rejestr cyklu życia, wersjonowane API, zdarzenia, logi, konfiguracja i kontrola uprawnień.
2. **AI Gateway** — adaptery providerów, limity kosztów i tokenów, pomiar użycia, wyłącznik awaryjny; do aktywacji pozostaje wyłączony.
3. **Pamięć i wiedza** — pamięć sesji/projektu/długoterminowa, indeksowanie i wyszukiwanie, retencja, eksport i usuwanie.
4. **Agenci i narzędzia** — rejestr agentów, jawne uprawnienia, ograniczone narzędzia, limity wywołań i pełny ślad audytowy.
5. **Fabryka produktów** — strony, aplikacje i automatyzacje, projekty, pliki, wersje, testy, QA, paczki dostawcze; publikacja tylko po ręcznej zgodzie.
6. **CRM** — klienci, zgłoszenia, wyceny, oferty, umowy, zadania i historia kontaktów; bez automatycznego outreach.
7. **Centrum finansowe** — księga, koszty, fees, refunds, payouts, budżety i raporty; żadnych automatycznych płatności ani transferów.
8. **Infrastruktura** — hosting, API, bazy, pliki, domeny, monitoring, backup i odtwarzanie; wdrożenia produkcyjne wymagają zgody.
9. **Security Center** — izolacja, konta, audyt, wykrywanie nadużyć, rate limits, uprawnienia i testy awaryjne.
10. **Automation Center** — harmonogramy, kolejki, procesy, powiadomienia i zadania cykliczne z idempotencją.
11. **Analytics** — KPI, koszty, rentowność, wykorzystanie zasobów i raporty z rozróżnieniem prognoz od rzeczywistej gotówki.
12. **Astra Cloud / panel** — spójny panel dla wszystkich modułów, osobne ustawienia i czytelne stany niedostępności.
13. **Instalacja PC-first / aktualizacje** — Windows/Linux/macOS, diagnostyka, migracje, backup i restore.
14. **Knowledge & Development Experience** — dokumentacja, historia, testy, diagnostyka, roadmapa i rejestr problemów.

## Kolejność integracji

- Najpierw wspólne kontrakty i rejestr modułów, aby żaden moduł nie był atrapą ani luźnym zestawem przycisków.
- Następnie zabezpieczenia i pamięć jako zależności wspólne.
- Potem agent/tools i fabryka produktów, CRM i finanse.
- Następnie automatyzacja, analityka, infrastruktura i Cloud.
- Na końcu instalacja/aktualizacje, pełna dokumentacja, regresja i odbiór na PC.
- BOS pozostaje odrębnym etapem po zakończeniu „Miasta”. Wyłącznie lokalny/izolowany staging, bez rzeczywistych ataków na produkcję lub cudze systemy.

## Bramy jakości

Każdy obszar musi przejść odpowiednie testy jednostkowe, integracyjne, bezpieczeństwa, błędów/awarii, kompatybilności, wydajności/zasobów i regresji. Testy CI nie zastępują odbioru na komputerze użytkownika, testów przeglądarkowych ani prób backup/restore. Błędy naprawiamy i powtarzamy pełny zestaw.

## Bramy operacyjne i prawne

- Brak kluczy API, modeli i wydatków do czasu osobnej decyzji; docelowy limit API 30 PLN/miesiąc musi być egzekwowany bez auto-doładowania.
- Brak Stripe Live, przelewów, transakcji, subskrypcji i zakupów.
- Brak publikacji, wysyłania ofert i kontaktowania klientów bez osobnej zgody.
- Użytkownik jest niepełnoletni; umowy, konto dostawcy płatności, dane firmowe i formalności muszą być obsłużone przez rodzica/opiekuna.
- Nie zbierać prawdziwych danych klientów, dopóki nie ma zweryfikowanej podstawy prawnej, polityki prywatności, retencji i procedur obsługi żądań.
- `master` pozostaje nietknięty; nie tworzyć dodatkowych gałęzi etapowych.

## Kryterium ukończenia całego etapu

Wszystkie 14 obszarów mają udokumentowany stan, działające funkcje w zadeklarowanym zakresie, jawne zależności i uprawnienia, brak pustych atrap, pełny zestaw testów i zaktualizowaną dokumentację. Dopiero wtedy raportujemy etap jako ukończony i czekamy na osobną komendę do BOS.
