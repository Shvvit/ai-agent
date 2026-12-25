## Product Factory — aktualizacja ZIP v2

Status modułu należy oceniać razem z całym cyklem produktu, a nie samą obecnością prymitywów ZIP. ZIP v2 jest zintegrowany z BusinessPipeline i CLI:
- tworzenie: `/product-package-v2 <product_id>`;
- weryfikacja: `/product-package-v2-verify <product_id>`;
- zasoby: ograniczone pliki z `products/<id>/assets/`, bez akceptowania symlinków;
- QA: tworzenie wymaga zatwierdzonego stanu produktu i ponownej kontroli artefaktu;
- kompatybilność: v1 pozostaje osobną ścieżką i nie jest automatycznie migrowane.

Ograniczenia: brak automatycznego wysyłania, hostingu, publikacji i wdrożenia. Testy listowania i ZIP v2 przeszły pełne CI dla commita `3a518b6`; ręczna akceptacja procesu dostarczenia pozostaje wymagana.


### Reguła nazwy manifestu ZIP v2
Zarezerwowana jest wyłącznie główna ścieżka `manifest.json` (case-insensitive). Zagnieżdżone zasoby o tej samej nazwie bazowej, np. `assets/MANIFEST.JSON`, są dozwolone, ponieważ nie zastępują manifestu archiwum. Potwierdzenie testem integracyjnym: PASS w CI dla commita `3a518b6`.

### Testy integracyjne assets ZIP v2
Testy obejmują pusty katalog assets (bez sztucznych wpisów katalogowych) oraz zachowanie pełnej ścieżki względnej dla zagnieżdżonych zasobów. Odbiór zależy od zielonego CI dla końcowego SHA.


### Podgląd zasobów Product Factory
CLI `/product-assets <id>` wyświetla bezpieczne metadane zasobów lokalnych (ścieżka, rozmiar, SHA-256). Lista nie wykonuje plików, odrzuca symlinki i pliki specjalne oraz egzekwuje limity eksportu.


### Spójność snapshotu assets
Paczka ZIP v2 jest budowana z bajtów odczytanych do pamięci. Modyfikacja pliku źródłowego po odczycie nie powinna zmienić bieżącego eksportu; test regresji został dodany i oczekuje na CI dla commita testowego.


### Odbiór snapshotu i granic assets
Test stabilności snapshotu przeszedł trzy wymagane workflow dla commita `57b9a51` (Astra tests, macOS compatibility, Windows installer). Dodatkowe testy limitów i złośliwych obiektów systemu plików są w trakcie odbioru na kolejnym SHA.


### Kolizje nazw assets
Automatyczny collector ZIP v2 i podgląd assets sprawdzają unikalność ścieżek po `casefold()`; status odbioru tej poprawki zależy od pełnego CI nowego SHA.


## Agenci i narzędzia — równoległa orkiestracja

Siedem ról specjalistycznych może być aktywowanych po konfiguracji AI Gateway. Sekwencyjna komenda `/orchestrate` pozostaje bez zmian; `/orchestrate-parallel` uruchamia maksymalnie trzy niezależne instancje specjalistów bez narzędzi workspace. Wyniki są ograniczone i zwracane w kolejności ról. Trwały rejestr delegacji i niezależne konfiguracje modeli per rola pozostają poza zakresem tej poprawki.
