# Public customer website and order journey

## Public routes
- `/` and `/cloud-index.html`: Astra marketing homepage.
- `/cloud-oferta.html`, `/cloud-realizacje.html`, `/cloud-proces.html`, `/cloud-wycena.html`, `/cloud-faq.html`: independent service, portfolio, process, brief and FAQ pages.
- `/zamowienie/`: Polish interactive configurator for websites, web applications and automations.
- `/panel/`: sign-in and existing customer/admin order panel.

## Customer request flow
- Visitors can use the configurator without an account. It opens a prefilled Gmail compose window addressed to `platonkindrat@gmail.com`, containing the brief. The visitor must review and send it; Astra does not send automatically or upload the local reference image. This intentionally uses the Gmail web compose URL instead of `mailto:`, which would launch the iPhone default mail app (for example Proton Mail). Gmail must be available in the browser or installed and signed in; the page cannot silently switch the iPhone default mail app.
- Authenticated customers submit the request to the cloud API. The server validates and stores the order in PostgreSQL, estimates a range, and queues deterministic intake review.
- Existing customers can sign in to view order status. Admins can review orders, update status, prepare proposals and create a Stripe Checkout link only when Stripe test configuration is separately completed and authorized.
- Public account registration remains disabled. The portal no longer advertises a registration action that the API rejects. Do not enable signup until an adult responsible operator has approved and published privacy, retention and legal/business arrangements.
- Stripe Live remains disabled; this change does not enable real payment collection.

## Operations and boundaries
- Cloud backend remains on Render Free in Frankfurt, with manual deploys and a temporary free PostgreSQL database. Do not store sensitive or production customer data until durable backups, retention and restore procedures are in place.
- CloudSite serves only allowlisted static assets via GET/HEAD; API routes are delegated to CloudApp.
- No customer messages are sent automatically. Email drafts require the visitor to review and send them.


## Mobile navigation and return path
- The Polish configurator includes a native HTML disclosure menu on small screens; it opens without depending on JavaScript.
- The configurator provides a persistent return-to-home link and a return link after the inquiry has been prepared or submitted.
- The browser's native back navigation and the existing step-level **Wstecz** button remain available.


## Gmail-only inquiry handoff
- Guest configurator opens Gmail web compose directly with the Astra inbox as recipient and the generated brief as the message body.
- It does not use `mailto:` and therefore does not invoke the iPhone default mail application. Sending remains a deliberate action by the visitor after reviewing the draft.
