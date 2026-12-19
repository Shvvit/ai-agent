## 2026-12-19 — Bounded core event bus and error contracts

- Added a synchronous in-process event bus with bounded subscribers/history/payloads, immutable JSON payloads, wildcard or exact-name subscriptions and per-handler failure isolation. It is not a durable queue.
- Added stable domain error codes and a sanitizer that never returns raw exception messages; task engine now stores only safe error codes.
- Hardened task engine input validation and repair-attempt limits.
- Aligned model-visible tool definitions with the exact registry used by the executor and stopped returning raw tool exception text to the model.
- Added unit tests and module documentation. Latest full cross-platform CI is still pending; earlier source snapshot passed 605 tests with 9 skips.

## 2026-12-19 — Read-only local control plane API

- Added loopback-only WSGI status, module catalog and local resource health endpoints under `/api/v1`; existing routes continue to pass through.
- Mutating methods are rejected, request path and content-length are bounded, responses use a stable JSON envelope and no-store/security headers.
- Health collection failures return a sanitized 503; AI flag reports `remote_requested`, not a claim that a provider is configured.
- Added API, method, malformed-input, health-failure, HEAD and loopback-bind tests. CI for this commit is pending.

# Changelog

## 2026-12-19 — Astra City foundations
- Added and documented the 14-domain module catalog.
- Expanded local memory with bounded short-term conversation memory and deterministic project-memory retrieval.
- Stabilized the scheduler heartbeat renewal test across macOS timing variations.
- Added read-only local control-plane endpoints for status, module inventory and resource health; mutations are rejected and the development API remains loopback-only.
- Added roadmap, configuration and troubleshooting documentation.
- No model API, Stripe Live, payments, production deployment, paid service, customer outreach, BOS or master merge was activated.

Earlier detailed history remains in Git commit history.
