# Changelog

## Unreleased — integrated Stage 1 development

- Added remote OpenAI-compatible model client with opt-in activation, function calling and local budget reservations.
- Made budget reservation atomic across multiple processes and reconciled provider usage.
- Added persistent polling scheduler with transactional due-job claiming.
- Added local CRM lead tracking and product lifecycle.
- Added static landing-page artifact generation with HTML escaping and safe CTA validation.
- Added explicit approval before marking a product delivered.
- Added fail-closed Linux bubblewrap/prlimit execution; unsupported hosts have no insecure fallback.
- Integrated model selection, budget, scheduler, leads and products into the CLI.
- Added tests for budget concurrency/restart, tool calling, scheduler concurrency/failure, product workflow and sandbox policy.
- Documented current functionality and explicit platform/billing limitations.
- Latest code CI run #217 passed across Linux/Windows and Python 3.12/3.13.
- No API credentials, paid requests, external outreach, financial transactions or production deployments were activated.
