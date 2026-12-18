# Public Astra site

The public site, order configurator, customer/admin panel and cloud API are served from one WSGI application by `api.cloud_server`. This avoids a cross-origin customer session and keeps the existing local desktop API isolated.

For a local preview with PostgreSQL configured, install `pip install ".[cloud]"`, set `DATABASE_URL`, `ASTRA_ALLOWED_ORIGIN`, `ASTRA_ADMIN_EMAIL` and `ASTRA_ADMIN_PASSWORD`, then run `python -m api.cloud_server`. The service listens on `PORT` (default 10000). The Render blueprint is in the repository root as `render.yaml`.

The current public Render Static Site is not changed automatically by this code; a new Web Service needs separate setup and an explicitly approved domain/cutover decision. The local development API (`python -m api.server`) remains loopback-only.
