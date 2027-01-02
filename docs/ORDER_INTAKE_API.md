# Astra order-intake API

## Current capability

The storefront can submit a customer quote request to `POST /api/orders`. The API validates the service/detail/style combination, contact fields, consent, category-specific requirements and complexity. A shared server-side pricing module calculates a non-binding PLN estimate and stores the range in grosz alongside the request. The response includes the estimate and a generated request ID. `GET /api/health` is a minimal health check.

The API intentionally has no public endpoint for listing or reading customer requests. The local desktop app can read requests from the same SQLite store and convert a selected request into a CRM lead after explicit confirmation; the link is recorded to prevent duplicate conversion. There is no payment processing, automatic email, external outreach, customer account system or production deployment.

## Run locally

Use Python 3.12 or 3.13 from the project root:

```powershell
$env:ASTRA_API_HOST = "127.0.0.1"
$env:ASTRA_API_PORT = "8765"
py -3.12 -m api.server
```

The same command serves the storefront and API from one origin: open `http://127.0.0.1:8765/` in a browser. Static routes are allowlisted to `index.html`, `app.js` and `styles.css`; `/api/*` is delegated to the order-intake API. The built-in WSGI server is for local development only, not public production traffic.

Environment:
- `ASTRA_API_HOST`: defaults to `127.0.0.1`; only loopback addresses (`127.0.0.0/8`, `::1`) and `localhost` are accepted. Public and wildcard binds are rejected because this development server has no authentication or TLS.
- `ASTRA_API_PORT`: defaults to `8765`.
- `ASTRA_ORDER_DB`: defaults to `<Astra user data directory>/orders.db`; an override must be an absolute path and is shared by the desktop app and local web server.
- `ASTRA_DATA_DIR`: optional absolute per-user data directory override; contains `astra.db`, `orders.db` and `workspace/` by default.
- `ASTRA_WORKSPACE_DIR`: optional absolute workspace override; desktop, CLI and worker share it.

## Request

`POST /api/orders`, `Content-Type: application/json`.

Required fields: `name`, `email`, `service`, `detail`, `style`, `consent: true`. Optional fields: `description`, `complexity` (`simple`, `standard`, `advanced`) and a service-specific `requirements` object. Website fields are `pages` and `features`; app fields are `users` and `workflow`; automation fields are `current_tools` and `trigger`. Each requirement is limited to 500 characters.

Allowed services/details:
- `website`: `landing`, `business`, `portfolio`, `store`
- `app`: `dashboard`, `booking`, `client`, `custom`
- `automation`: `workflow`, `integration`, `reports`, `custom`

Allowed styles: `modern`, `elegant`, `bold`, `friendly`.

Maximum JSON request body: 16 KiB. Maximum five order submissions and five reference uploads per client address in separate 15-minute windows per process. The in-memory limiter is a local-development safeguard only; it is not distributed across workers or instances.

## Privacy and production blockers

The API stores name, email, selected service/style, project description, service-specific requirements, complexity and a server-calculated estimate. Do not expose it publicly until a clear privacy notice, lawful processing basis, retention/deletion policy, access-controlled admin interface, TLS reverse proxy, durable abuse protection, backup policy, monitoring and security review are in place.

An optional reference image can be uploaded after order creation using `POST /api/orders/{uuid}/reference` with the raw image body and its `image/png`, `image/jpeg` or `image/webp` content type. Maximum size is 5 MiB. The server checks basic file signatures (and PNG dimensions), generates a random filename, stores it under `data/order_uploads/` with restrictive local permissions and records SHA-256 metadata. Files are outside the static web root and there is no public read endpoint. This is not antivirus scanning; do not expose the development server publicly. No card data or payment data is collected. Production payments remain out of scope until the owner has a compliant legal/payment arrangement.

## Security model and known limits

- No CORS headers are emitted; browser requests are intended to be same-origin.
- When an Origin header is present, scheme and authority must match the request host.
- The API has no public read route for orders or attachments and no administrative route.
- Authenticated GET /api/cloud/orders is read-only; job processing is performed by the dedicated worker or the order-submission flow, never as a side effect of listing orders.
- PayPal checkout validates the HTTPS public base URL before creating a payment-request record, so a missing deployment URL cannot leave an orphan pending payment.
- The development WSGI server is single-process and strictly loopback-only; attempts to bind a public or wildcard address are rejected.
- SQLite data is stored locally at the configured path; operators must protect the file and backups.
- The process-local rate limiter uses a bounded sliding window and a hard cap of 4,096 client/scope buckets. At capacity, new client keys are rejected until expired buckets can be reclaimed; active buckets are never evicted to make room. State resets on restart and is not shared across processes, so distributed protection is still required before a public multi-instance launch.
- This module is not a substitute for production authentication, privacy/legal review, penetration testing or deployment hardening.


## Local request lifecycle

The desktop app can advance a request through `new → reviewed → proposal → won`, or mark an open request as `lost`. Terminal states cannot be advanced again. This is an internal local workflow only; it does not send offers, confirm payments or change a customer's external account.


## Local backup of private reference uploads
The CLI `/backup` command creates a separate `order-uploads-<timestamp>.zip` beside the order database snapshot. It rejects symlinks and special files, enforces per-file/count/total-size limits, verifies the ZIP CRC and relative archive paths, and publishes the archive atomically. Keep this archive private because it may contain customer-provided reference images. Restore the archive with `storage.backup.restore_directory_backup` while all Astra processes are stopped. The helper validates paths and file types, rejects symlinks and duplicate entries, applies strict size/count limits, extracts into a staging directory and atomically swaps the destination while preserving the previous directory if the swap fails.


The desktop-owned local storefront supports IPv4 loopback and IPv6 loopback (`::1`). It selects the matching socket family and continues to reject public/wildcard addresses.


### Reference image constraints
Reference uploads accept PNG, JPEG and WebP only. The intake layer inspects image headers and rejects dimensions above 10,000 pixels on either side or 20 million total pixels. JPEG SOF and WebP VP8X/VP8/VP8L headers are checked; this is a dimension guard, not a full decoder/CRC integrity check.


## Cloud order status

The authenticated admin status endpoint enforces guarded transitions: new → reviewed → proposal → won, with lost available from each open state. Repeating the current status is idempotent. Terminal states cannot be reopened through the status endpoint. Payment capture updates won only through the verified provider settlement path.
