

### ZIP v2 primitives
Biblioteczny builder/verifier ZIP v2 jest dostępny i ma testy round-trip oraz tamper checks. Następny krok to podłączenie go do rzeczywistego cyklu produktu i zachowanie weryfikacji paczek v1; nie traktować samego API jako ukończonej fabryki.


### Integracja Product Factory v2
Metody pipeline i CLI obsługują osobne paczki v2, wiążąc główny `index.html` z artefaktem QA i zachowując ścieżkę v1. Kolejne prace: pełny CI, obsługa edytora/zasobów produktu jako wejścia wieloplikowego i testy end-to-end z generatorem.


### Wejściowe zasoby wieloplikowe
Domyślny pipeline/CLI zbiera zasoby z `products/<id>/assets/` z kontrolą typów plików, symlinków i limitów. Kolejny krok: rozszerzyć generator produktu o bezpieczny zapis i podgląd takich zasobów, a następnie potwierdzić CI.
