

## Product Factory v2 — kolejny blok
Fundament `business.delivery_manifest` dostarcza deterministyczne manifesty wieloplikowe z limitami i walidacją ścieżek. Kolejne kroki bez zmiany formatu v1:
1. Dodać generator wieloplikowego bundle do izolowanego workspace.
2. Dodać zapis paczki ZIP v2 z allowlistą i limitami wpisów, kompresji i całkowitego rozmiaru.
3. Rozszerzyć verifier o jawne rozpoznanie v1/v2, zachowując ścisłą walidację starego formatu.
4. Dodać testy round-trip, traversal, kolizji nazw, symlinków, ZIP bomb, CRC, przerwanego zapisu i kompatybilności v1.
5. Uruchomić pełne CI dla końcowego commita; status modułu pozostaje partial do czasu odbioru E2E.
