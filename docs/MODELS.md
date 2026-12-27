# Remote model configuration

The model client is disabled by default. No API request is sent unless `AI_ENABLED=true`.

Required environment:
- `AI_ENABLED=true`
- `AI_PROVIDER=openrouter` or `openai_compatible`
- `AI_MODEL=<provider model id>`
- `AI_API_KEY` or `OPENROUTER_API_KEY`
- `AI_INPUT_USD_PER_MILLION` and `AI_OUTPUT_USD_PER_MILLION`
- `AI_USD_PLN_RATE`
- Optional `AI_MONTHLY_BUDGET_PLN` (defaults to 30 PLN)
- Optional `AI_MAX_OUTPUT_TOKENS` (defaults to 2048)

Before each call Astra validates a bounded message/tool schema (up to 100 messages, 32 tools, 256 KiB per message, 1 MiB serialized request and 2 MiB streamed provider response), then reserves a conservative estimate based on UTF-8 prompt bytes, per-message overhead and the configured maximum output tokens. Model endpoints are validated as HTTPS URLs without embedded credentials, query strings or fragments. A persistent SQLite ledger rejects requests that would exceed the monthly local limit. Successful provider usage is reconciled; uncertain outcomes consume the reservation.

**Important:** this is a local guard, not a provider-side account limit. Incorrect or stale prices, FX rates, or provider usage can cause an invoice to differ. Configure a spending cap in the provider account as an additional independent safeguard. Live paid calls have not been tested and remain disabled in the repository's default configuration.


Provider endpoint restrictions:
- `AI_BASE_URL` must use HTTPS on the default port (443), without userinfo, query strings or fragments.
- DNS endpoints must have syntactically valid public-style labels; localhost, local suffixes, malformed labels and numeric TLDs are rejected.
- Literal IP endpoints are accepted only when Python classifies the address as globally routable. Astra does not resolve DNS during configuration validation; enforce trusted DNS and outbound network policy at the hosting layer as well.
