# Astra Analytics — lokalne raportowanie

## Zakres
business.analytics.LocalAnalytics tworzy zagregowany snapshot z jawnie przekazanych lokalnych magazynów CRM, produktów, projektów, księgi przychodów/kosztów i podglądu podziału zysku.

## Bezpieczeństwo i prywatność
- Moduł jest tylko do odczytu i nie tworzy własnej bazy ani historii metryk.
- Raport nie zawiera nazw firm, kontaktów, opisów leadów ani opisów projektów.
- Szacowane wartości CRM nie są traktowane jako gotówka.
- Podgląd skarbca nie tworzy alokacji i nie wykonuje transferów.
- Brak sieci, modeli AI, powiadomień i skutków zewnętrznych.

## Ograniczenia
To snapshot punktowy, nie historia KPI ani pełny rachunek zysków i strat. Dane księgi zależą od ręcznego wprowadzania lub zweryfikowanych źródeł. Waluta i miesiąc są przekazywane jawnie.


## Optymalizacja odczytu
Liczba projektów jest pobierana przez `ProjectStore.count_projects()` za pomocą SQL `COUNT(*)`, bez ładowania opisów i ścieżek workspace do pamięci. Raport nie odczytuje całej listy projektów tylko po to, aby policzyć rekordy.
