## 2026-12-19 — Agent and tool registries

- Added `AgentManager` with explicit `ready`/`disabled`/`planned` states, safe registration, bounded metadata and fail-closed dispatch. Default agent/planner remain disabled without a configured model; specialist roles are visible but unavailable.
- Added `ToolRegistry` as the single source of callable tool schemas and integrated it with `BaseAgent` and `ToolExecutor`. Unknown/disabled tools, invalid types, missing/extra arguments and out-of-range values are rejected. `run_python` is blocked from agent tool dispatch.
- Added tests for role lifecycle, malformed registration, model-off behavior, schema validation, registry immutability and tool-dispatch failures.
- Scheduler lease-renewal test fix is committed separately as `80fc4ba`; its GitHub Actions matrix passed on Ubuntu, Windows and macOS, including PostgreSQL integration and Windows installer checks.
- Local full suite: 578 passed, 9 skipped, 0 failed; compileall passed. CI for the agent/tool changes is pending.

## 2026-12-19 — Local memory foundation (explicit and offline)

- Implemented bounded process-local session memory and explicit project-scoped SQLite memory using the existing `WorkspaceStore`.
- Added deterministic text retrieval/ranking, project-scoped deletion, JSON metadata validation and strict input-size limits.
- Added `MemoryManager`, `MemoryIndex`, compatibility exports and explicit fail-closed embeddings API; no automatic conversation persistence, network calls or inference.
- Added focused tests for project isolation, ranking, deletion, session bounds/LRU, invalid roles, malformed/oversized metadata and disabled embeddings.
- Full local suite: 563 passed, 9 skipped, 0 failed; compileall passed. Cross-platform CI for this change is pending.

## 2026-12-19 — Astra 14-area module catalog and readiness visibility

- Added an immutable, validated catalog for the 14 agreed Astra product areas, including truthful readiness states, current capabilities, known gaps and dependency validation.
- Added CLI `/modules` so the local application reports module readiness without pretending partial or disabled features are complete.
- Replaced the empty roadmap with the full „Miasto” scope, integration order, test gates and operational/legal boundaries; added `docs/MODULE_CATALOG.md`.
- The catalog is descriptive only: it does not activate AI, workers, network access, payments or production deployment.
- Local verification on the source snapshot: 553 passed, 9 skipped, 0 failed; compileall passed. Cross-platform CI for the resulting commit is pending.

## 2026-12-19 — Public website customer journey (deployed)

- Fixed the cloud homepage's canonical `/cloud-index.html` route.
- Added a no-account configurator path that prepares a reviewable email draft; nothing is sent automatically and guest details are not stored by Astra.
- Kept authenticated order creation, deterministic intake review and customer/admin order status panel.
- Removed the misleading public registration form while signup remains deliberately disabled pending adult approval and published privacy/retention terms.
- Added route, configurator and panel regression coverage and `docs/WEBSITE_CUSTOMER_FLOW.md`.
- CI passed: Ubuntu 540 passed / 8 skipped per Python version; Windows 536 / 12 per version; macOS 538 / 10 per version; PostgreSQL 8 passed; Windows installer build and smoke tests passed.
- Deployed commit `d21d5890dd9d36989dd967ba1ab9570a1648dd1e` to Render Free in Frankfurt; health check and homepage request returned HTTP 200. Auto-deploy remains off.
- Public registration, Stripe Live, payments and automatic outbound messages remain disabled; `master` remains untouched.

## 2026-12-19 — Render staging Blueprint and PostgreSQL TLS hardening

- Prepared the existing `render.yaml` for a separate Frankfurt staging API and PostgreSQL database; the existing public static site is unchanged.
- Configured the smallest free web plan and free 1 GB Postgres plan, disabled automatic deploys, kept public registration off, and forced Stripe Live mode off.
- Bound allowed/public origin to Render's documented `RENDER_EXTERNAL_URL`; admin credentials remain private Dashboard prompts.
- Hardened remote PostgreSQL connection handling: Render's private connection URL now gets `sslmode=require` automatically when omitted; explicitly weaker SSL modes are rejected. Local test DB URLs remain unchanged.
- Added regression coverage for TLS defaulting and explicit insecure-mode rejection.
- Documented free database expiry (30 days), 1 GB storage, lack of backups, free web sleep and the staging-only boundary.
- No resources were provisioned or deployed by this commit; no secrets or Stripe credentials were added. `master` remains untouched.

# Changelog

## 2026-12-18 — Stripe Sandbox onboarding and configuration readiness

- Added `docs/STRIPE_SANDBOX_SETUP.md` with exact backend environment names, webhook event types, test-only activation boundaries and end-to-end verification checklist.
- Updated README to distinguish the local desktop treasury from the cloud Stripe integration and to state that the user's Sandbox account is not connected.
- Added the missing Stripe test configuration placeholders to `.env.example`; live mode remains disabled by default.
- Verified the existing Render resource: `Astra` is a Static Site rooted at `web`; it does not host the cloud API. The repository Blueprint describes a separate `astra-cloud` Web Service, but no backend service or Stripe secrets have been provisioned.
- No deployment, database provisioning, secret entry, real payment, payout, paid resource or master merge was performed.
- GitHub Actions passed on the configuration commit `b95577de369a1d960765a852a729fb0181809727`: Ubuntu/Windows Python 3.12/3.13 matrix, macOS Python 3.12/3.13 compatibility, PostgreSQL integration, package smoke tests and dependency audits all succeeded.

- Verification: local order notification changes passed CI on `e420ed4ea03be88a85110165f66b3868df7f15db`: 3,042 passed, 48 skipped, 0 failed across Ubuntu/Windows/macOS Python 3.12/3.13; PostgreSQL integration 6 passed; Windows installer build and install/uninstall smoke tests passed; no known dependency vulnerabilities. Installer artifact: `17267253390`.

## 2026-12-18 — Local order alerts and offline sales safeguards
- Added persistent, deduplicated desktop alerts for new local order-intake records; existing records are seeded silently on first launch and the notification history is bounded.
- Desktop checks for new requests every 10 seconds while running and refreshes the order view before alerting.
- Documented that local order intake is loopback-only and cannot accept Internet orders without approved hosting; documented the moneybox as bookkeeping rather than a payment processor and clarified minor/legal boundaries.
- Added regression tests for initial seeding, one-time notifications, ordering and invalid limits.
- No payment processor, bank account, public listener, hosting, model API, outbound contact or production deployment was enabled.


- CI follow-up: first run found a portfolio disclosure assertion mismatch; the concept card now explicitly labels Concept 04 as a fictional brand. Full matrix rerun is required on the corrected branch head.

## 2026-12-18 — First-client website concept and delivery safeguards
- Added a responsive fictional local-services website concept at `web/demo-firma.html`; it is clearly disclosed as a demo, contains no fabricated client claims or testimonials, and uses no remote assets or data collection.
- Linked the concept from the portfolio and added static security/disclosure regression tests.
- Added `docs/CLIENT_DELIVERY_PLAYBOOK.md` with discovery, scoping, QA, acceptance, handover, minor-status, payment and production-release safeguards for the selected Oferia opportunity.
- No outreach, paid contact, contract, customer-data intake, payment, production deployment or master merge was performed.

## 2026-12-18 — Public project inquiry email handoff
- Added required client name and reply-to email fields to the public and cloud project brief pages.
- Added a prepared inquiry email addressed to `platonkindrat@gmail.com`; visitors review the message and send it themselves through their own email app. No automatic email sending, server upload, or order creation occurs.
- Preserved the local brief download and added regression tests for field labels, validation, recipient, mailto behavior, English copy, and the no-auto-send privacy boundary.

# Changelog

## Unreleased — Astra multi-page marketing site (2026-12-18)

- Reworked the public marketing site navigation into six independent pages: Home, Offer, Projects, Process, Quote and Brief, and FAQ. The navigation is aligned to the upper-left area and remains consistent across desktop and mobile layouts.
- Reduced Home to a focused introduction and CTA; moved services, demo concepts, process, pricing/brief and FAQ content onto their own pages instead of presenting the whole offer as sections on Home.
- Moved the local-only brief builder to the dedicated quote/brief page. It still downloads a text file in the browser and does not submit customer data or create an order.
- Added matching cloud-page variants with cloud order and customer-panel destinations preserved; expanded the cloud server's strict static-file allowlist to serve those five explicit pages and added route regression coverage.
- Added regression checks for all page files, navigation destinations, accessibility, page metadata, demo disclosures and local-only brief handling. CI verification is pending.


## Unreleased — Stage 4: free-tier cloud intake and hosting preparation

- Added strict allowlist and length/type validation for queued cloud order reviews; malformed enums, unexpected requirement fields, non-string values, oversized descriptions and invalid estimate bounds are rejected.
- Added a deterministic on-demand intake worker invocation after order creation and when the authenticated order list is opened. It processes only deterministic order-intake review jobs and never runs customer code or invokes an AI model.
- Expanded the customer/admin panel to show the full order brief, requirements and estimate using safe DOM text rendering; restored an active session after page reload and kept admin status controls synchronized after updates.
- The Render Blueprint starts the web API only; it does not start a polling worker process. Queue work is attempted synchronously on user requests, so no work runs while the service is idle and the free service is asleep.
- Added regression coverage for worker lifecycle, strict intake schema, blank-field manual review, and cloud static-path traversal/method restrictions.
- Documented a no-card Neon Free PostgreSQL option, Render setup, hosting limits and the pre-launch privacy/business-information checklist.
- Public registration remains disabled by default. No deployment, database, API key, payment, customer outreach or external account configuration was performed.
- Final cross-platform CI passed on branch head `51eeaa64f4f56b1917df01ec86728cf6982fff11`: Ubuntu Python 3.12/3.13 each 470 passed and 5 skipped; Windows Python 3.12/3.13 each 466 passed and 9 skipped; macOS Python 3.12/3.13 each 468 passed and 7 skipped. PostgreSQL integration passed (5 tests), package smoke tests and dependency audits passed. The Windows installer verify/build/install/uninstall smoke workflow also passed.

## Unreleased — Stage 3: automatic static HTML quality verification

- Added static-HTML verification to the core task engine. HTML deliverables are checked after creation; failed checks can trigger bounded repairs through the same configured model and are re-verified.
- Added safe-path enforcement, a 120 KB repair-context limit and finite retry handling. No code execution or extra model was introduced.
- Added integration tests for valid/invalid HTML and automatic repair of a failed quality check.

## Unreleased — Stage 3: safer and more capable workspace tools

- Adjusted the positive static-HTML QA test fixture to include a safe CTA link required by the existing quality gate; no production validation rule was weakened.

- Added bounded workspace directory listing that omits secret files, private key material, local databases, sensitive credential directories and symlinks.
- Restricted agent file reads/writes from common secret and database paths while allowing inert .env.example/.env.sample/.env.template files.
- Expanded the single-model agent's tool set with directory listing, Python syntax-only validation and deterministic static-HTML QA; no shell or arbitrary code execution was exposed.
- Added security and regression coverage for secret-path denial, bounded listings and safe inspection tools.

## Unreleased — Stage 3: desktop background automation

- Corrected the CSV-worker regression fixture to use actual line separators after CI exposed a malformed test CSV; full CI rerun is required.

- Desktop now starts the persistent scheduler worker automatically while the application is open, sharing the existing SQLite leases and local workspace. It performs a graceful stop on close and documents lease recovery for tasks that outlive the shutdown window.
- Added regression coverage for worker thread shutdown and offline CSV report execution through the worker.

## Unreleased — Stage 3 foundation: treasury and profit allocation

- Added manual income/expense entry in Desktop and CLI, plus explicit CLI commands to preview, edit and confirm a monthly profit allocation. Financial events are audit logged; no transfers are made.

- Added a persistent local treasury planner with editable owner/reserve/growth/operations percentages; initial default is 60/15/15/10.
- Monthly allocations are calculated from recorded net income after recorded expenses, use integer grosz and largest-remainder rounding, and preserve immutable one-time monthly snapshots.
- Added validation, duplicate-allocation protection, currency/month scoping and regression tests. The treasury records plans only and never moves money.

## Unreleased — public website foundation (2026-12-16)

- Added an isolated, dependency-free Polish marketing site under `web/`, designed for free static hosting. It does not expose the Astra desktop app or local-only backend.
- Added Render Free Static Site deployment instructions: root directory `web`, no build command, publish directory `.`.
- Added pytest regression checks for document metadata, duplicate IDs, absence of forms/scripts/inline handlers, unsafe URL schemes and external asset dependencies.
- Contact channel remains an explicit pre-launch placeholder; no customer data is collected. Public deployment and production sales are not yet enabled.

## Unreleased — integrated Stage 1 development

- Split macOS compatibility checks into an independent workflow after run #579 showed Ubuntu/Windows completing while both macOS jobs remained queued for over an hour. The primary CI gate now runs Ubuntu/Windows without being held by macOS runner allocation; macOS retains the full Python 3.12/3.13 compile, pytest, package smoke and dependency audit checks in a separate workflow. This isolates queue delays but does not guarantee macOS runner availability.

- Added CI concurrency control for the shared working branch: one matrix run remains active while GitHub retains only the newest pending run. In-progress matrices are not cancelled, all six OS/Python combinations remain enabled, and redundant queued runs no longer accumulate indefinitely.

- Added a local customer handover ZIP for QA-approved products. The package includes the HTML artifact, handover instructions and a JSON integrity/QA manifest; it rechecks the QA fingerprint, applies size bounds, writes atomically and never uploads or publishes the package.

- Hardened SQLite backup and restore URI handling by generating percent-escaped file URIs from resolved paths. Filenames containing spaces, question marks, fragments or percent signs can no longer be misinterpreted as SQLite URI options.
- Added backup/restore regression coverage for filenames containing reserved URI characters.
- Added a cross-platform, low-privilege process manager: bounded-memory O(limit) same-user top-N listing, direct PID lookup, OS-derived account identity with Windows domain preservation, and graceful termination guarded by interactive confirmation, one-use approval, PID creation-time revalidation both before and after confirmation, and system-process protections. No shell, command-line/environment disclosure or forced kill.
- Bounded the in-memory one-use approval registry, validated action labels and expired-entry cleanup to prevent unbounded memory growth from pending approvals.
- Bounded agent conversation history to 40 messages by default, preserving complete user/assistant pairs, and capped individual task input at 256 KiB.
- Hardened Linux sandbox timeout handling: executor now starts a dedicated process session and kills the entire process group on timeout, preventing orphaned child processes. Captured output is read from a bounded tail with an explicit truncation marker.
- Added regression coverage for output truncation, POSIX process-group cleanup, invalid approvals and fail-closed behavior on unsupported platforms.
- Added a deterministic static HTML quality gate; product readiness now requires structural, responsive metadata and active-content/link safety checks in addition to recorded QA notes.
- Added remote OpenAI-compatible model client with opt-in activation, function calling and local budget reservations.
- Made budget reservation atomic across multiple processes, reconciled provider usage and strictly validated finite Decimal reservation/settlement values and bounded monthly-limit configuration.
- Added persistent SQLite scheduler with cross-process leases, expired-lease crash recovery and bounded exponential retry backoff. Job names and JSON payloads are size/type bounded before storage.
- Added standalone cross-platform `astra-worker` process with graceful shutdown; scheduled jobs no longer depend on the interactive CLI loop.
- Removed unsafe host-process execution from Python validation: generated scripts are syntax-parsed only. Actual execution now requires a typed CLI confirmation, one-use approval and Linux sandbox; unsupported hosts fail closed.
- Added regression tests proving syntax validation does not execute generated code.
- Added CRM-linked proposal drafts with scope, deliverables, price, currency and expiry; drafts remain local and require manual review and sending.
- Added proposal validation and workspace-confinement tests.
- Added a deterministic offline end-to-end integration test spanning worker, task engine, workspace, CRM/proposals, product delivery, audit and backup/restore.
- Hardened audit redaction for common key-name variants and bounded nested payload sizes.
- Fixed the audit tamper test to bypass SQL guards deliberately, so it tests hash-chain detection rather than expecting an ordinary UPDATE to succeed.
- Scheduler no longer releases an active lease when a job is disabled; persistent handler errors omit raw exception messages to avoid leaking secrets.
- Workspace file reads/writes are bounded to 2 MB by default; writes use atomic replacement.
- CRM and product inputs now have explicit type/size bounds. CTA URL validation rejects malformed HTTPS URLs, embedded credentials and control characters.
- Added local CRM lead tracking and product lifecycle.
- Added static landing-page artifact generation with HTML escaping and safe CTA validation.
- Added explicit approval before marking a product delivered.
- Added fail-closed Linux bubblewrap/prlimit execution; unsupported hosts have no insecure fallback.
- Integrated model selection, budget, scheduler, leads and products into the CLI.
- Added hash-chained local audit events, common credential-field redaction and task lifecycle audit entries.
- Added SQLite online backup, integrity validation, atomic restore utility that refuses targets with SQLite sidecars, and `/audit` and `/backup` CLI commands.
- Added tests for audit tampering/redaction and backup/restore integrity.
- Expanded CI to Ubuntu, Windows and macOS with Python 3.12/3.13, dependency vulnerability auditing and bytecode compilation.
- No API credentials, paid requests, external outreach, financial transactions or production deployments were activated.

- Added a tag-triggered release workflow that waits for the full six-platform/Python CI matrix, builds wheel and source packages, and attaches SHA-256 checksums to a GitHub Release. Added Windows PowerShell and Linux/macOS installers that verify the downloaded wheel digest before creating an isolated virtual environment. This is release infrastructure only; no version tag or public Astra release has been created.

- Added fail-closed browser destination policy with network disabled by default, HTTPS-only URLs, domain allowlisting and rejection of localhost, non-public IPs, embedded credentials, non-default ports and query/fragment URLs. This is URL validation, not browser automation.
- Added least-privilege sandbox capability declarations and bounded resource-limit configuration validation; OS-level enforcement remains the responsibility of the actual sandbox executor.
- Added a compatibility ProcessManager facade over the existing approval-gated ManagedComputer.
- Added regression tests for URL policy, network defaults, allowlist boundaries, sandbox permissions and resource-limit validation.

- Added a persistent task lifecycle facade with bounded JSON payload validation, list/get/claim, pause/resume/cancel/retry and crash recovery operations.
- Added regression coverage for task lifecycle transitions, concurrent claims, malformed payloads and process-manager tests that remain deterministic when the CI runner uses a hard-coded fake PID.

- Added a persistent task lifecycle manager with bounded JSON payload validation and pause/resume/cancel/retry/recovery operations.
- Wired configured CPU, memory, process, file, descriptor, wall-time and output limits into the Linux sandbox executor rather than leaving resource-limit settings as declarations only.
- Installers now clean up newly created virtual environments after failed installation attempts; CI parses both Windows install and uninstall scripts.
- Release workflow requires an existing stable semantic version tag before publishing.

- Added cross-platform package smoke testing: build wheel/sdist, install into a fresh virtual environment, launch installed CLI/worker entry points and verify package uninstall.

- Added a lightweight Tkinter desktop application with agent task submission, local task history, CRM/product views and system health display. Added a Windows per-user installer with Python 3.12/3.13 and Tkinter checks, isolated virtual environment, Start Menu/optional desktop shortcuts, and a conservative uninstaller that preserves workspace and user data. CI now parses both Windows desktop installer scripts. These additions await CI and user-PC acceptance testing; they do not complete the remaining Stage 1 scope or create a published release.


## Unreleased — Astra Web storefront prototype
- Added a responsive public service storefront with service selection, per-category configurator questions, four live design-style previews, local-only reference-image preview and indicative scope-based price ranges.
- Added a non-submitting demo completion state. The prototype deliberately does not collect or transmit customer details, store orders, upload files or accept payments until a secure backend and privacy process are implemented.
- Added storefront documentation and structural/regression tests.

- Applied the Astra dark visual theme to the desktop application, including navigation, tables, controls and chat surfaces.


## 2026-12-15 — Stage 2 started: order intake foundation
- Added a minimal WSGI order-intake API using only Python standard-library components and SQLite.
- Added strict service/detail/style allowlists, bounded field lengths and request size, required contact consent, same-origin validation, no-store/security response headers, and a process-local rate limit.
- Connected the storefront configurator to submit a real JSON request and display a server-generated request reference. Failed submissions remain on the form with an error message.
- Reference images are not uploaded; payments and public order-reading/admin endpoints remain disabled.
- Added API tests for persistence, validation, origin enforcement, content type, malformed JSON, rate limiting, health and unsupported routes.
- API defaults to loopback; public deployment, privacy/retention policy, admin authentication, durable distributed rate limiting and browser-based verification remain outstanding.

- Extended the desktop CRM with a local incoming-requests view; added a bounded recent-order query that excludes email from returned list data and tests for limit validation.

- Added explicit desktop conversion of an incoming quote request into a CRM lead, with a persistent one-time link and duplicate-conversion guard.

- Added lead source tracking, desktop manual lead capture and locally saved outreach drafts that require a user-provided offer and are never sent automatically.

- Expanded static website generation with four safe visual themes, optional service cards, responsive semantic layout and escaped customer content.

- Expanded order configuration with service-specific requirements and complexity-based estimate bands, including server-side validation and CRM transfer.

- Added a shared server-side pricing calculator with complexity multipliers; quote ranges are returned to customers and persisted with incoming requests.

- Added desktop actions for creating review-only proposal drafts and generating static demo sites with automated QA and a delivery ZIP.

- Added guarded quote request status transitions and combined same-origin storefront/API development server with allowlisted static assets and CSP headers.
- Removed the external Google Fonts import; the storefront now uses system fonts and makes no required third-party asset requests.

- Added Stage 2 scope and acceptance criteria, including explicit local-only limitations and customer-acquisition workflow.

- Added private reference-image upload for quote requests, strict size/type checks, generated storage paths, SHA-256 metadata and desktop order details.

- Updated storefront and API documentation for private reference-image upload and corrected outdated preview-only notes.

- Added a deterministic scheduled CSV reporting recipe that runs locally without AI inference, shell commands or network access.

- Documented and integrated the offline CSV reporting recipe into the Stage 2 acceptance checklist.

- Added desktop scheduling controls for offline CSV reports and enable/disable management of persistent jobs.

- Centralized per-user data/workspace paths across desktop, local API, CLI and worker so they share the same local state regardless of launch directory.

- Added isolated local project records/directories and dedicated Projects and Clients views in the desktop app; renamed System to Settings.

- Added IPv6 loopback server binding support while keeping public interfaces blocked; updated Stage 2 acceptance for Projects and Clients views.

- Added resolved local storage paths to desktop Settings and normalized CSV report paths for cross-platform output consistency.

- Added explicit local storefront start/stop/open controls to desktop Settings, backed by a loopback-only server controller with lifecycle and port-conflict tests.

- Added bounded CSV import for manually reviewed prospect records, CRM deduplication and explicit no-scraping/no-outreach behavior.

- Fixed the CLI backup command's missing shared order-database path import and added bounded, verified, atomic ZIP backups of private order reference uploads alongside the order SQLite snapshot.
- Added regression tests for archive contents, CRC verification, symlink rejection and attachment size limits.

- Fixed desktop storefront server startup on IPv6 loopback (`::1`) by selecting an AF_INET6 WSGI server; added an IPv6 health-check regression test with an explicit skip when the runner lacks IPv6 loopback.

- Added safe restore for private upload ZIP archives, including traversal/symlink/duplicate/size checks, staging extraction and rollback-safe directory replacement; documented the procedure.

- Added persistent per-lead CRM activity history and a desktop timeline view; record lead creation, updates, proposal/outreach drafts and storefront-order conversion without sending messages.

- Added a desktop CRM editor for lead status and notes, with validation and persistent activity-history recording; covered successful updates and invalid statuses with UI-controller tests.

- Added per-lead CRM tasks with validated optional timezone-aware deadlines, UTC normalization, open/done/cancelled states, activity history integration and desktop controls to add and complete tasks.

- Added CRM tasks linked to leads, with optional timezone-aware ISO 8601 deadlines, bounded descriptions, open/done/cancelled transitions and activity-history events; exposed task management in desktop and CLI.
- Hardened task text and status validation and added regression tests for invalid types, control characters, deadlines and transitions.

- Added a resource smoke test that submits 100 valid storefront requests from distinct loopback clients, verifies all records are persisted, and bounds elapsed time and traced Python allocations; the delivery ZIP is also size-checked.

## 2026-12-16 — Stage 2 CI verification
- Confirmed the final automated CI matrix on commit `d6ceb71236d17323f6414f82093ebc83cb8edaf0`: Ubuntu, Windows and macOS with Python 3.12 and 3.13 all passed (6/6 jobs).
- Confirmed package build/install smoke tests and dependency audits passed in all six jobs.
- Recorded the remaining manual acceptance gate: installation and end-to-end desktop/storefront/CRM/product/worker/backup-restore checks on the user's PC. Stage 2 is not marked complete until this is performed and documented.

## Unreleased — Windows EXE installer build

- Added PyInstaller packaging for the desktop application and Inno Setup configuration for a per-user Windows setup executable.
- Added a reproducible PowerShell build script with Python version checks and SHA-256 output.
- Added a Windows Actions workflow that runs the full test suite before packaging and uploads the setup executable as a short-lived artifact.
- Added regression checks for installer configuration; actual Windows packaging and PC installation remain pending CI and user acceptance.


## 2026-12-16 — Windows installer path fix
- Corrected the PyInstaller spec root calculation: `SPECPATH` points to the spec directory, so the repository root is `parents[1]`, not `parents[2]`.
- Updated the regression test and documented the previous CI failure. A successful build and executable smoke test are still required before an installer can be distributed.


## 2026-12-16 — Windows installer: atomowe poprawki i pełniejszy smoke test

- Ustalono, że poprzedni workflow uruchomił się na pośrednim commicie przed aktualizacją testu regresyjnego. Powiązane pliki są teraz publikowane jednym atomowym commitem.
- Wzmocniono test obliczania root repozytorium na podstawie rzeczywistej semantyki pathlib.
- Workflow anuluje przestarzałe buildy po nadejściu nowego commita oraz testuje sumę kontrolną, instalację, uruchomienie aplikacji, odinstalowanie i zachowanie danych użytkownika.


## 2026-12-16 — Windows installer PowerShell invocation fix
- Fixed the Inno Setup compiler invocation by storing the resolved executable path as a scalar and splatting a separate argument array; added regression checks for the exact invocation pattern.
- Documented run #19: full verification passed and PyInstaller built the desktop executable, but compiler invocation failed before installer generation, so no smoke test or artifact upload occurred.


## Stage 3 verification — 2026-12-16

- Full CI matrix passed on the verified Stage 3 code head: Ubuntu/Windows Python 3.12 and 3.13, macOS Python 3.12 and 3.13.
- Windows installer build and smoke test passed; the generated artifact is recorded in `PROJECT_STATE.md`.
- Physical-PC acceptance, remote API activation and business launch remain separate, not-yet-performed actions.


## 2026-12-17 — Stage 4 cloud foundation (in progress)
- Added PostgreSQL-backed cloud account/order API with tenant isolation, password/session security, CSRF, exact-origin CORS, authentication throttling and admin status workflow.
- Added same-origin cloud web server for marketing site, configurator and customer/admin panel; retained the loopback-only local API.
- Added HTTPS desktop API client, Render web-service blueprint, cloud deployment docs and cloud-specific regression tests.
- Cloud worker is only a placeholder and is not included in the free Render blueprint. No production deploy, database, paid service, API spend, payments or external customer communication was performed.
- Full desktop integration, durable database configuration, privacy/legal readiness and final test/production acceptance remain open.


## 2026-12-17 — Stage 4 implementation verification
- Added desktop Astra Cloud tab for account login and order-list synchronization; credentials are not persisted.
- Preserved existing Static Site compatibility by serving a separate `web/cloud-index.html` from the new cloud WSGI service.
- Hardened cloud startup to require an external PostgreSQL URL with TLS, an exact HTTPS origin, and admin credentials; public registration remains disabled by default until privacy readiness.
- CI passed on Ubuntu, Windows and macOS across Python 3.12/3.13, including PostgreSQL integration (2 passed), package smoke tests, dependency audits and Windows installer build/smoke test.
- Stage 4 remains open pending database provisioning/backup, privacy/legal readiness, deployment authorization and live acceptance.


## 2026-12-17 — Stage 4: durable cloud intake worker
- Added transactional PostgreSQL queue insertion for every cloud order.
- Added leased, concurrent-safe worker claims, crash recovery, bounded retries/backoff and result persistence.
- Implemented deterministic order-intake review briefs without AI inference, arbitrary customer-code execution or external communication.
- Added worker unit and PostgreSQL integration tests.
- Fixed registration consent submission and documented current worker scope and hosting constraints.
- CI verification and production deployment are pending.

## 2026-12-17 — Stage 4 operational hardening

- Hardened administrator bootstrap, session cleanup, same-site cookies and origin validation.
- Added a database-aware readiness probe and surfaced the completed intake-review brief in the authenticated customer/admin panel.
- Added private PostgreSQL backup and explicitly confirmed restore scripts, static regression tests and CI shell-syntax validation.
- Live Render/Neon provisioning, real backup/restore rehearsal, legal/contact details and production acceptance remain pending owner-side setup.


### CI verification completed

- Final hardening matrix passed: Ubuntu 473 passed/6 skipped per Python 3.12 and 3.13; Windows 469 passed/10 skipped per Python 3.12 and 3.13; macOS 471 passed/8 skipped per Python 3.12 and 3.13; PostgreSQL integration 6 passed.
- Windows installer build, launch smoke test and uninstall/data-preservation check passed. Live hosting and operator acceptance remain outstanding.


## 2026-12-17 — Neon database provisioning
- Verified the connected Render and Neon accounts. Existing Render Astr site is a static site and was left untouched.
- Created Neon Free project astra-production in Frankfurt (aws-eu-central-1), PostgreSQL 17, default branch main; Neon reports the branch ready.
- Neon Free account rejected a custom compute suspend interval; provider defaults remain in effect. History retention was set to the accepted Free-plan maximum (6 hours).
- No connection string or admin secrets were configured in Render, no Render cloud service was created, and no deployment or public cutover was performed. Stage 4 remains incomplete.


## 2026-12-17 — Public website redesign
- Replaced the basic static landing page with a responsive premium-style Astra digital studio website: clear service positioning, concept-only portfolio previews, delivery process, project brief builder, FAQ and conversion-focused calls to action.
- Added a local-only brief download; no contact data is uploaded and no order is submitted by the public static site.
- Matched the cloud landing page visual system and retained cloud-only order and customer-panel routes there.
- Added regression tests for navigation anchors, mobile layout/accessibility markers, demo disclosures, local brief generation and cloud routes.
- Existing Render Static Site continues to publish `web/index.html`; a push to the connected branch may auto-publish the updated static site. The cloud API/Web Service remains undeployed.
- CI and live browser verification are pending; this update does not complete Stage 4 or enable customer intake/payment.

- Follow-up regression fixes: updated the existing public-site audit to validate the local-only brief form (instead of the obsolete no-form expectation), and fixed the cloud-page brand link to target a real section. Full CI rerun pending.


## 2026-12-18 — Website usability refinement
- Added responsive mobile navigation and a keyboard-accessible skip link to the public and cloud marketing pages.
- Corrected the storefront accessibility regression test's escaped regular expressions and added mobile navigation regression coverage.


## 2026-12-18 — Astra website visual polish
- Refined public and cloud site styling: background texture, ambient gradients, typography hierarchy, cards, portfolio previews, form focus states, buttons, and mobile spacing.
- Kept the implementation dependency-free and preserved reduced-motion support.
- Added regression assertions for the visual layer.


## 2026-12-18 — Website information architecture refinement
- Adopted a familiar digital-studio structure: clear offer navigation, service deliverables, concept showcase, process, transparent pricing factors, and a focused brief CTA.
- Added service deliverable lists and a pricing explainer for scope, complexity/integrations, and post-launch operating costs.
- Clarified the brief as the next step; kept local-only generation and existing no-submission behavior on the static public site.
- Preserved concept-only portfolio disclosures and added responsive styling plus regression tests.


- Final pass: aligned mobile navigation labels and the public CTA with the actual local brief workflow; corrected the mobile-navigation ID test regex. Full CI for the final branch head remains pending verification.


- Updated the public-site structural audit to expect the two intentional inline scripts: accessible mobile navigation and local-only brief generation. This corrects an outdated assertion; full CI rerun pending.


## 2026-12-18 — Mobile menu button alignment
- Shifted the complete three-line mobile menu button 8px to the left on all public and cloud site pages; the icon itself and menu behavior are unchanged.


## 2026-12-18 — Mobile menu button flush-left alignment
- Moved the full mobile menu button to the far-left edge of the viewport/header on all public and cloud pages, replacing the previous small offset. Desktop navigation is unchanged.


## 2026-12-18 — Mobile header overlap repair and lead-intake clarification
- Reserved 54px of left-side space in the mobile navigation row so the flush-left hamburger button no longer overlaps the Astra wordmark; applied to all public and cloud pages.
- Added regression checks for the menu/brand spacing on public and cloud pages.
- Documented that the current public brief remains local-only and is not a server-side lead form; no false claim of working order intake was introduced.
- No unsolicited marketing emails sent. Outbound Gmail connection is not confirmed.


## 2026-12-18 — English-only website localization
- Translated all six public website pages and all six cloud counterpart pages into English, including navigation, service copy, process, portfolio disclosures, project brief form, FAQ, status text, accessibility labels and SEO metadata.
- Set the document language to English (`lang="en"`) across all twelve pages.
- Updated regression tests to verify English copy and preserve the local-only project brief privacy boundary.
- No backend intake, order submission, payment processing or email sending was enabled by this translation.


## 2026-12-18 — English localization final QA
- Removed remaining mixed Polish UI labels and script status strings from all public and cloud pages.
- Corrected the project brief heading and translated the remaining cloud form placeholder.
- Added a regression test that rejects known Polish UI strings and requires English document language on all twelve pages.
- Source-level localization audit passed for all twelve HTML pages; full CI and live-site verification are pending.


## 2026-12-18 — English localization verified and deployed
- GitHub Actions passed on Ubuntu, Windows and macOS across Python 3.12/3.13; PostgreSQL cloud integration passed. Test counts and workflow IDs are recorded in `PROJECT_STATE.md`.
- Render deployment `dep-dci7bl1ksfps73frv7vg` is live for website commit `8e48135aee35dd4214ac4d26ba191a55898e35bd`.
- All twelve HTML pages were source-audited for English language metadata and remaining Polish UI strings.
- No prospect emails were sent. Lead research is not customer acquisition; electronic marketing requires prior consent. The current public brief remains local-only and the cloud inquiry backend remains undeployed.


## 2026-12-18 — Local sales overview and lead-readiness ranking
- Added a deterministic, offline CRM completeness score with transparent field weights and missing-evidence explanations.
- Added a sales overview that separates open-pipeline estimates from estimated won-record value and never treats either as received cash.
- Added the CLI `/sales` report; no scraping, web access, AI inference, outreach, hosting or external service is involved.
- Added unit tests for scoring, malformed records, ranking, status-specific next steps and estimate separation.


## 2026-12-18 — Sales report desktop integration and scoring corrections
- Added the CRM desktop **Raport sprzedaży** action, reusing the offline sales report.
- Corrected average completeness to include every CRM record, not only the top 50 ranked records.
- Clarified that a non-empty contact field and HTTPS-shaped source URL still require human verification.
- Neutralized terminal control characters in company names before displaying ranked records.
- Added regression tests for large CRM lists, terminal control characters and the desktop report.


## 2026-12-18 — Verification of local sales workflow
- CI passed for the sales report and desktop CRM integration on Ubuntu, Windows and macOS with Python 3.12 and 3.13.
- Ubuntu: 494 passed, 6 skipped per Python version; Windows: 490 passed, 10 skipped; macOS: 492 passed, 8 skipped.
- PostgreSQL integration passed (6 tests); dependency audits found no known vulnerabilities; Windows installer verification, build and install/uninstall data-safety smoke tests passed.
- Recorded the intermediate test-fixture escaping failure and its correction in commit `7123cae0ff631762b2be2c9b6769d87502b3b67e`.


## 2026-12-18 — Managed sandbox lifecycle
- Added bounded per-job sandbox workspaces with ownership markers, unique identifiers, expiry cleanup and conservative refusal to delete unrecognized or symlinked directories.
- Added a permission-gated facade for the existing Linux bubblewrap/prlimit Python executor; network and host-level capabilities are rejected.
- Added regression coverage for lifecycle, cleanup integrity, capacity and least-privilege enforcement.
- CI verified on commit `7688b821500003e62529879c15f05c63d41edff3`: 3,006 passed, 48 skipped, 0 failed across Ubuntu/Windows/macOS and Python 3.12/3.13; PostgreSQL integration 6 passed; Windows installer build and install/uninstall smoke test passed.
- Browser automation and cross-platform OS sandboxing remain separate gaps.


## 2026-12-18 — Project treasury payment-control foundation

- Added a provider-neutral payment-control store with atomic, idempotent booking of normalized provider-verified payment-success events into the existing finance ledger.
- Added available-balance calculations, payout reservations, guardian-token-gated approval state, and manual reconciliation of transfers already completed outside Astra.
- Added recurring hosting/domain cost schedules that create at most one monthly review request after explicit operator action and refuse to over-reserve insufficient ledger funds.
- Added a desktop Skarbonka view for ledger balance, payout requests and recurring costs.
- Added validation, duplicate-event, duplicate-payment, insufficient-funds, replay, concurrency and desktop-surface regression tests.
- CI passed on `bae4d102ba76be7dd664e2069d093173af90a0a9`: 3,132 passed, 48 skipped, 0 failed across Ubuntu/Windows/macOS Python 3.12/3.13; PostgreSQL integration 6 passed; Windows installer build and install/uninstall data-safety smoke test passed; dependency audits completed successfully. Artifact `17268289301`.
- The first CI attempt revealed an underfunded recurring-cost test fixture; it was corrected in the follow-up commit before the passing full matrix.
- No payment provider, checkout, bank account, webhook endpoint, card data, transfer API, automatic bill payment or production transaction was configured or activated. Live money movement remains blocked pending guardian/legal setup and a provider-specific adapter.


## 2026-12-18 — Stripe Checkout technical integration (test-mode only)

- Added Stripe-hosted one-time Checkout Session creation with idempotency and fail-closed live-mode gating.
- Added timestamped webhook signature verification, strict paid-session normalization, PostgreSQL payment requests/events and gross-revenue ledger.
- Added admin-only quote-to-checkout endpoint and payment-link controls in the admin panel; customers can open the Stripe-hosted payment page.
- Added focused adapter/API/PostgreSQL integration tests. CI passed on `f275e6e55c0659300d8ae1ffce76f102934bae2d`: 3,222 passed, 60 skipped, 0 failed across Ubuntu/Windows/macOS Python 3.12/3.13; PostgreSQL integration 8 passed; dependency audits and Windows installer smoke test passed. Artifact `17270739889`.
- No Stripe account, API key, webhook secret, live mode, payout, bank account, production deployment or real transaction activated.
- Payouts and automatic supplier billing remain external: funds must settle to the verified project bank account, and the hosting provider must charge a payment method attached to that same account.


## 2026-12-19 — Mobile navigation and configurator return path
- Added a native, keyboard-operable mobile menu to the Polish storefront, with no JavaScript dependency.
- Added persistent and post-completion links back to the Astra home page from the project configurator.
- Added regression checks for the menu and return links. CI and production deployment are pending.


## 2026-12-19 — Gmail-only guest inquiry handoff
- Replaced the guest configurator mailto link with a direct Gmail web compose URL, preventing iPhone from selecting its default mail client (such as Proton Mail).
- Preserved the Astra recipient and customer reply contact in the draft; the visitor must still review and send manually.
- Added regression checks for the Gmail target and absence of mailto. CI, iPhone acceptance and deployment pending.


## 2026-12-19 — Gmail-only inquiry handoff deployed
- CI passed for Astra tests, macOS compatibility and Windows installer workflows.
- Deployed commit `01925d05e22f374e57c3f11417fa6f0206f56be6` to Render; deployment `dep-dcjfdk59el5s739et0rg` reached `live`.
- Render build succeeded and post-deploy HTTP checks returned 200 for the home route and `/healthz`.
- Manual iPhone acceptance remains pending. Render auto-deploy remains disabled and `master` was not changed.


## 2026-12-19 — Anonymous server-side lead intake
- Replaced guest Gmail compose handoff with direct same-origin submission to the cloud API; the customer's device no longer opens Gmail or Proton Mail.
- Added PostgreSQL lead inbox and admin-only API/panel view, schema validation, explicit consent requirement, strict Origin check and rate limiting.
- No automatic email/push notification is configured. New requests are available in the administrator panel.
- CI, database integration, security/failure tests and production deployment pending; deployment requires adult privacy/retention review.


## 2026-12-19 — Anonymous lead intake verification
- CI passed across Ubuntu and Windows Python 3.12/3.13; macOS 3.12/3.13 passed (one unrelated flaky lease-timing test passed on rerun).
- PostgreSQL 16 integration: 9 passed. Windows installer verification/build, JS syntax check, Python compilation and dependency audit passed.
- Production deployment deliberately held pending adult privacy/retention approval and backup/restore readiness. Lead submissions are stored in the admin panel; email/push notification is not configured.
