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
