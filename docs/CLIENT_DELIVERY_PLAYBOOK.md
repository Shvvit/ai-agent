# Astra — first paid website delivery playbook

Status: preparation only; no client contract, acceptance, payment or production release is implied.

## Chosen opportunity

- Platform: Oferia / Zleceniowo
- Listing: https://oferia.com.pl/pl/zlecenie/1601
- Title: "Strona WWW, IT, grafika"
- Listing terms visible on 2026-12-18: remote, deadline within one month, budget 1,000–5,000 PLN net, valid through 2027-01-16.
- The listing contains no business sector, page count, required features, content status, CMS preference or hosting requirements. Do not promise a fixed price or delivery date until these are confirmed.
- The listing currently shows two proposals. The opportunity is competitive but still open according to the listing snapshot.

## Current demo asset

- Public concept page: \`web/demo-firma.html\`
- Portfolio entry: Astra "Concept 04 — local service business".
- Northline Home is explicitly fictional. The page is a visual direction, not a delivered client project, reference or testimonial.
- It contains no third-party assets, trackers, remote fonts, data collection or contact details invented for a real company.
- It is a static responsive HTML/CSS page. It does not claim CMS, ecommerce, booking, payments or custom backend functionality.

## Discovery checklist before a binding quote

1. Business name, industry, audience and geographic coverage.
2. Goal of the site and primary conversion action.
3. Required page list and content owner.
4. Features: forms, booking, catalogue, ecommerce, multilingual content, integrations or member area.
5. Existing domain, hosting, CMS and migration constraints.
6. Logo, brand guide, copy, photographs and rights to use them.
7. Accessibility, SEO, analytics and privacy requirements.
8. Who approves the work, who owns the domain and who signs/accepts the contract.
9. Deadline, review rounds, maintenance and post-launch support.
10. Legal controller/contact details and agreed payment/acceptance process.

## Safe delivery sequence

1. Obtain the actual brief through a channel where the client has chosen to contact us.
2. Confirm that the adult legal representative is involved in contracting, invoicing/tax handling and payment arrangements as required.
3. Write a scope with explicit inclusions, exclusions, deliverables, revision limit, milestones, acceptance criteria and change-request process.
4. Prepare a fixed quote only after the scope is understood; otherwise quote a paid discovery stage only if legally and commercially appropriate.
5. Build in an isolated project workspace. Do not run client-provided code or scripts outside the approved sandbox.
6. Run static HTML QA, link checks, responsive review, accessibility checks, dependency/security review and manual browser testing.
7. Deliver a preview and collect written acceptance of the agreed scope.
8. Publish only after explicit production authorization and confirmation of domain/hosting ownership.
9. Record received funds only after a responsible adult verifies the actual bank transaction. A ledger entry is not proof of funds and Astra does not hold money in escrow.
10. Package source, assets, handover notes, credentials transfer instructions and a SHA-256 manifest. Never place passwords or private keys in the handover archive.

## Commercial and legal boundaries

- No offer is sent automatically. No paid contact is purchased.
- No client has been won and no revenue is recorded.
- Do not cold-email scraped/public business addresses without a valid legal basis and required prior consent.
- Do not publish a payment account, invented company details, fake reviews, client logos or fake case studies.
- The project owner is under 18. Do not accept a contract or payment flow without the required involvement of a parent/legal representative and appropriate legal/tax review.
- The local Treasury is an accounting planner, not a bank account, payment processor or escrow service.
- Do not enable public registration or collect real customer data until \`docs/LAUNCH_READINESS.md\` is completed and verified.
- Hosting, AI API activation, paid services, outbound messages and production deployment require their separately defined authorization.

## Known technical limits

- The cloud order API and panel exist in source but are not confirmed deployed or live-tested.
- The public brief builder is local-only; it does not create a server order or send an email automatically.
- Cloud intake review is deterministic and does not generate a complete customer website.
- The site builder currently targets static HTML landing pages, not arbitrary full-stack applications.
- Render Free may sleep. No 24/7 execution guarantee is made.
- A demo page is not evidence of client acceptance or production readiness.


## Polish demo variant

- Polish-language concept: `web/demo-firma-pl.html`.
- English-language concept: `web/demo-firma.html`, with a visible link to the Polish version.
- Portfolio now links to the Polish concept by default. Both pages are static, responsive, self-contained and use no external assets, trackers or real customer details.
- Northline Home is fictional. Replace all brand, service, coverage, contact, legal and pricing information only after the actual client confirms it in writing.


## Automatyczny test lokalnego procesu klienta
`tests/test_customer_workflow.py` odtwarza izolowaną symulację od utworzenia leada i potwierdzenia briefu, przez szkic oraz zatwierdzenie oferty, aż do produktu, QA, ZIP v2 i lokalnego oznaczenia przekazania. Test sprawdza powiązanie historii CRM, zadania, artefaktu i manifestu. Nie wysyła wiadomości, nie wykonuje płatności i nie oznacza fikcyjnej symulacji jako rzeczywistego klienta ani przychodu.
