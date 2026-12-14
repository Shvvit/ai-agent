# Changelog

## Unreleased — integrated Stage 1 expansion

- Added remote OpenAI-compatible model client with opt-in activation.
- Added persistent monthly budget reservations and provider usage accounting.
- Added persistent polling automation scheduler.
- Added local CRM lead tracking and product lifecycle.
- Added static landing-page artifact generation with HTML escaping and safe CTA URL validation.
- Added explicit approval before marking a product delivered.
- Replaced unrestricted Python subprocess execution with fail-closed Linux bubblewrap/prlimit sandbox execution.
- Integrated model selection, budget, scheduler and business workflows into the CLI.
- Added budget concurrency/restart tests, scheduler failure tests, business workflow tests and sandbox policy tests.
- Expanded package discovery to include automation and business modules.
- Documented budget guarantees and cross-platform/security limitations.
- No API credentials, paid requests, external outreach, financial transactions or production deployments were activated.
