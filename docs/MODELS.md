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

Before each call Astra validates a bounded message/tool schema (up to 100 messages, 32 tools, 256 KiB per message, 1 MiB serialized request and 2 MiB streamed provider response), then reserves a conservative estimate based on UTF-8 prompt bytes, per-message overhead and the configured maximum output tokens. Model endpoints are validated as HTTPS URLs without embedded credentials, query strings or fragments. A persistent SQLite ledger rejects requests that would exceed the monthly local limit. Successful provider usage is reconciled; uncertain outcomes consume the reservation. `/budget` reports committed cost, remaining headroom and `over_budget_pln`; the latter makes post-request provider-cost overruns visible instead of hiding them behind a zero-clamped remaining balance. Actual settlement values are also bounded to the ledger's supported 0–1,000,000,000 PLN range; invalid or unrepresentable values are rejected before the reservation is mutated.

**Important:** this is a local guard, not a provider-side account limit. Incorrect or stale prices, FX rates, or provider usage can cause an invoice to differ. Configure a spending cap in the provider account as an additional independent safeguard. Live paid calls have not been tested and remain disabled in the repository's default configuration.

Provider endpoint restrictions:
- `AI_BASE_URL` must use HTTPS on the default port (443), without userinfo, query strings or fragments.
- DNS endpoints must have syntactically valid public-style labels; localhost, local suffixes, malformed labels and numeric TLDs are rejected.
- Literal IP endpoints are accepted only when Python classifies the address as globally routable. Astra does not resolve DNS during configuration validation; enforce trusted DNS and outbound network policy at the hosting layer as well.

## Offline verification

The remote gateway's unit tests use mocked HTTP responses and temporary SQLite ledgers. They verify the default-off behavior, request construction, credential and pricing gates, budget rejection before network access, and conservative reservation settlement when a provider outcome is unknown. These tests do not contact a model provider and do not incur API charges.

The integration remains intentionally inactive until the owner configures a provider-side spending cap, confirms the exact model's current input/output prices and exchange rate, supplies credentials through a private environment/secret manager, and explicitly enables `AI_ENABLED`. Do not put keys in `.env.example`, source control, issue comments, or chat messages.
