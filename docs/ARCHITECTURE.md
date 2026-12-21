

## Product Factory — ZIP v2 primitives
- `business.delivery_zip` buduje deterministyczne archiwa v2 z manifestem v2.
- Weryfikacja jest in-memory i nie wykonuje ekstrakcji; wymaga zgodności wpisów z manifestem, limitów rozmiaru/kompresji, typów plików, SHA-256 i CRC.
- API pozostaje na razie odseparowane od BusinessPipeline; format v1 jest nadal jedynym formatem używanym przez istniejący handover.


## Product Factory — integracja ZIP v2
- `BusinessPipeline.create_delivery_package_v2(product_id, files)` tworzy paczkę v2 dla produktu po QA; `index.html` jest wiązany bajtowo z artefaktem zatwierdzonym, a dodatkowe zasoby przekazywane są jako bytes.
- `verify_delivery_package_v2` weryfikuje manifest i zawartość bez ekstrakcji, a następnie porównuje `index.html` z artefaktem QA.
- Dotychczasowe metody `create_delivery_package` i `verify_delivery_package` pozostają ścieżką v1. CLI udostępnia osobne komendy v2.


Domyślna ścieżka v2 dołącza dodatkowe pliki z katalogu `products/<id>/assets/` (rekurencyjnie), odrzucając symlinki i pliki specjalne. Jawne mapowanie bajtów nadal jest dostępne dla integracji programistycznych.
