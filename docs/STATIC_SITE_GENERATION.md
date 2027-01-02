# Static website generation

The local product pipeline can generate a self-contained HTML landing page using `BusinessPipeline.build_static_site`.

Supported styles: `modern`, `elegant`, `bold`, `friendly`. The template uses fixed local CSS and no external fonts, scripts, trackers or remote assets. Optional service cards are plain text and limited to ten entries.

All customer text is escaped before insertion. CTA destinations are restricted to publicly routable HTTPS URLs on port 443 or local page anchors. Private/loopback/link-local IPs, local DNS suffixes, malformed host labels and non-default ports are rejected before HTML generation. The output must pass `business.quality.inspect_static_html` before the product can reach `ready`.

This is a static-site generator, not a full-stack application generator. Forms, authentication, payment processing, databases, server-side features and production deployment require separately scoped implementation and security review.


## Release artifact boundary
The release QA rejects all remote assets and non-anchor resource URLs, including remote images, stylesheets, fonts, SVG references and media. External HTTPS navigation links and local page anchors are allowed. Forms, inputs and buttons are rejected because this generator does not implement a backend or interactive form handling. The inspector reads only bounded regular files and rejects symlinks, FIFOs and files that change size during inspection. Local image uploads and bundled assets are not supported by this generator.


## ZIP handover verifier hardening
The handover verifier does not extract archive entries. It accepts only stored/deflated entries and, where Unix metadata is present, only regular files (or entries without a declared file type). Unix symlinks and special files are rejected before content is read. These checks complement the exact three-entry allowlist, duplicate-name rejection, byte limits, manifest/SHA-256 comparison and CRC verification. This is a ZIP-format security boundary, not the multi-file Product Factory v2 implementation.


## File-handle boundary for handover packages
The package builder and verifier open source HTML and ZIP files through bounded regular-file descriptors, reject final symlinks/special files, compare file identity before and after opening, and detect size/mtime changes during reads. ZIP verification operates on the already-bounded in-memory byte buffer rather than reopening a mutable path. This narrows path-swap and TOCTOU exposure; it does not protect against a privileged local attacker who can mutate the workspace concurrently on platforms without no-follow support.


## Bounded QA state transitions

The transition into `ready` and the explicitly approved transition into `delivered` read the HTML through the same bounded regular-file descriptor helper used by package creation and verification. Each transition compares the bytes before and after static QA and hashes the verified in-memory bytes; it does not use an unbounded `Path.read_bytes()` call. A changed artifact fails closed and cannot advance the product state.


## Kontrast CTA i obsługa klawiatury
Wszystkie cztery motywy generatora używają kontrastu tekstu CTA do tła co najmniej 4.5:1 (WCAG AA dla zwykłego tekstu) i widocznego wskaźnika `:focus-visible`. Test regresji generuje każdy motyw, odczytuje faktyczny token CSS i oblicza współczynnik kontrastu. Nie zastępuje to pełnego audytu dostępności ani ręcznego testu na urządzeniach.
