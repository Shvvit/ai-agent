# Static website generation

The local product pipeline can generate a self-contained HTML landing page using `BusinessPipeline.build_static_site`.

Supported styles: `modern`, `elegant`, `bold`, `friendly`. The template uses fixed local CSS and no external fonts, scripts, trackers or remote assets. Optional service cards are plain text and limited to ten entries.

All customer text is escaped before insertion. CTA destinations are restricted to HTTPS URLs or local page anchors. The output must pass `business.quality.inspect_static_html` before the product can reach `ready`.

This is a static-site generator, not a full-stack application generator. Forms, authentication, payment processing, databases, server-side features and production deployment require separately scoped implementation and security review.


## Release artifact boundary
The release QA rejects all remote assets and non-anchor resource URLs, including remote images, stylesheets, fonts, SVG references and media. External HTTPS navigation links and local page anchors are allowed. Forms, inputs and buttons are rejected because this generator does not implement a backend or interactive form handling. The inspector reads only bounded regular files and rejects symlinks, FIFOs and files that change size during inspection. Local image uploads and bundled assets are not supported by this generator.
