

Dalszy fundament Product Factory v2 obejmuje budowanie i weryfikację ZIP w pamięci, bez ekstrakcji. Nadal nie ma integracji tego API z cyklem produktu, więc status pozostaje `partial`.

Product Factory v2: BusinessPipeline udostępnia osobne API tworzenia/weryfikacji paczek ZIP v2, a CLI ma komendy /product-package-v2 i /product-package-v2-verify. Domyślna paczka zbiera pliki z katalogu products/<id>/assets/ z ograniczeniami i ochroną przed symlinkami. Stare API v1 pozostaje osobne.
