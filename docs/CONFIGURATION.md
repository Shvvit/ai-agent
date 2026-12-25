# Konfiguracja Astra AI

## Bezpieczne wartości domyślne
- `AI_ENABLED=false` — brak żądań do dostawcy modeli.
- `AI_PROVIDER=openrouter`, `AI_MODEL=`, `AI_BASE_URL=https://openrouter.ai/api/v1`.
- `AI_MONTHLY_BUDGET_PLN=30` — limit aplikacyjny, nie gwarantowany limit faktury providera.
- `AI_INPUT_USD_PER_MILLION`, `AI_OUTPUT_USD_PER_MILLION`, `AI_USD_PLN_RATE` muszą być jawne i dodatnie przed użyciem API.
- Lokalny serwer: `ASTRA_API_HOST=127.0.0.1`, `ASTRA_API_PORT=8765`.
- Ścieżki danych/workspace powinny być bezwzględne i prywatne dla konta użytkownika.

## Sekrety
Klucze API, `DATABASE_URL`, sekrety Stripe i hasła administratora ustawiaj wyłącznie w prywatnym środowisku procesu lub menedżerze sekretów hostingu. Nie commituj wypełnionego `.env`, nie wklejaj kluczy do czatu i nie zapisuj ich w logach.

## Płatności
Stripe Live pozostaje wyłączony. Włączenie wymaga osobnej autoryzacji i legalnej konfiguracji przez uprawnioną osobę dorosłą. Nie uruchamiaj płatności, publicznego hostingu ani automatycznego kontaktu bez osobnej zgody.
