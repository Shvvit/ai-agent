

## Product Factory — ZIP v2 primitives
- `business.delivery_zip` buduje deterministyczne archiwa v2 z manifestem v2.
- Weryfikacja jest in-memory i nie wykonuje ekstrakcji; wymaga zgodności wpisów z manifestem, limitów rozmiaru/kompresji, typów plików, SHA-256 i CRC.
- API pozostaje na razie odseparowane od BusinessPipeline; format v1 jest nadal jedynym formatem używanym przez istniejący handover.
