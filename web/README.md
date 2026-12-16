# Astra public website

This directory is an isolated, dependency-free static marketing site. It does not import or expose the Astra desktop app, local storefront API, CRM, filesystem tools, scheduler, model connector, credentials, or customer data.

## Local preview

Open `index.html` in a browser. No build step, package manager, Python runtime, or third-party JavaScript is required.

## Render deployment (free Static Site)

Create **New → Static Site** (not Web Service), connect `Shvvit/ai-agent`, and configure:

- Branch: `work/pc-first-no-model`
- Root Directory: `web`
- Build Command: leave empty
- Publish Directory: `.`

Use the Free plan. The resulting `*.onrender.com` address and HTTPS are provided by Render. Do not configure a paid service, persistent disk, environment secret, or backend for this static site.

## Before accepting real customer enquiries

Replace the contact placeholder only after a real business contact channel and legal business information have been approved. Add a privacy notice and any legally required disclosures before collecting personal data. This page currently has no form, analytics, cookies, payment flow, or data collection.

## Scope and limitations

This is an informational landing page only. It does not process orders, accept payments, create accounts, run AI models, or provide customer dashboards. Hosting this folder does not deploy the desktop agent or its local-only storefront backend.
