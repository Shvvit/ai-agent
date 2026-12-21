## Product Factory — aktualizacja ZIP v2

Status modułu należy oceniać razem z całym cyklem produktu, a nie samą obecnością prymitywów ZIP. ZIP v2 jest zintegrowany z BusinessPipeline i CLI:
- tworzenie: `/product-package-v2 <product_id>`;
- weryfikacja: `/product-package-v2-verify <product_id>`;
- zasoby: ograniczone pliki z `products/<id>/assets/`, bez akceptowania symlinków;
- QA: tworzenie wymaga zatwierdzonego stanu produktu i ponownej kontroli artefaktu;
- kompatybilność: v1 pozostaje osobną ścieżką i nie jest automatycznie migrowane.

Ograniczenia: brak automatycznego wysyłania, hostingu, publikacji i wdrożenia. Pełny odbiór modułu nadal wymaga testów końcowych dla kolejnych zmian i ręcznej akceptacji procesu dostarczenia.
