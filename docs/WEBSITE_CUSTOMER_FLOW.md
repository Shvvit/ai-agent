# Public customer website and order journey

## Public routes
- `/` and `/cloud-index.html`: Astra marketing homepage.
- `/cloud-oferta.html`, `/cloud-realizacje.html`, `/cloud-proces.html`, `/cloud-wycena.html`, `/cloud-faq.html`: independent service, portfolio, process, brief and FAQ pages.
- `/zamowienie/`: Polish interactive configurator for websites, web applications and automations.
- `/panel/`: sign-in and existing customer/admin order panel.

## Customer request flow
- Visitors can submit the configurator without an account. The browser sends the JSON brief same-origin to `/api/cloud/public-leads`; the server validates it, rate-limits submissions and stores it in PostgreSQL. No mail application opens and no message is sent from the visitor's device. The optional local reference image remains a preview and is not uploaded.
- Authenticated customers submit the request to the cloud API. The server validates and stores the order in PostgreSQL, estimates a range, and queues deterministic intake review.
- Existing customers can sign in to view order status. Admins can review orders, update status, prepare proposals and create a Stripe Checkout link only when Stripe test configuration is separately completed and authorized.
- Public account registration remains disabled. The portal no longer advertises a registration action that the API rejects. Do not enable signup until an adult responsible operator has approved and published privacy, retention and legal/business arrangements.
- Stripe Live remains disabled; this change does not enable real payment collection.

## Operations and boundaries
- Cloud backend remains on Render Free in Frankfurt, with manual deploys and a temporary free PostgreSQL database. Do not store sensitive or production customer data until durable backups, retention and restore procedures are in place.
- CloudSite serves only allowlisted static assets via GET/HEAD; API routes are delegated to CloudApp.
- Public leads are visible only to an authenticated administrator at `/panel/` through `/api/cloud/leads`; customer sessions cannot read the lead inbox. No email notification is currently configured, so the admin checks the panel for incoming requests.


## Mobile navigation and return path
- The Polish configurator includes a native HTML disclosure menu on small screens; it opens without depending on JavaScript.
- The configurator provides a persistent return-to-home link and a return link after the inquiry has been prepared or submitted.
- The browser's native back navigation and the existing step-level **Wstecz** button remain available.


## Gmail-only inquiry handoff
- Guest configurator opens Gmail web compose directly with the Astra inbox as recipient and the generated brief as the message body.
- It does not use `mailto:` and therefore does not invoke the iPhone default mail application. Sending remains a deliberate action by the visitor after reviewing the draft.


## Public lead intake
- Anonymous requests are validated with the shared order schema, require explicit contact consent, require the exact configured HTTPS Origin, and are rate-limited per source address (10 requests per 15 minutes under the cloud API limiter).
- Leads are stored separately from customer accounts in PostgreSQL and exposed only to admin-role sessions. The panel renders user-provided content via text nodes, not HTML.
- The service currently stores and displays leads; it does not send email or push notifications. The admin must sign in to the panel to review them.
- Before collecting real customer information, an adult responsible operator must approve the privacy notice, retention/deletion policy and business/legal arrangements. Database backups and restore procedures also remain a known operational requirement.
