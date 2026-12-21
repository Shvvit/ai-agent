

Dalszy fundament Product Factory v2 obejmuje budowanie i weryfikację ZIP w pamięci, bez ekstrakcji. Nadal nie ma integracji tego API z cyklem produktu, więc status pozostaje `partial`.


Product Factory v2 ma teraz integrację z BusinessPipeline i osobne komendy CLI. Obsługuje wiele plików przez API pipeline; interfejs CLI generuje v2 z zatwierdzonego `index.html`. Status pozostaje `partial` do czasu potwierdzenia pełnego CI i szerszego pokrycia funkcjonalnego.


CLI v2 dołącza teraz pliki z `products/<id>/assets/`; umieszczenie CSS/JS/obrazów w tym katalogu daje wieloplikową paczkę. Weryfikacja pozostaje bez ekstrakcji.
