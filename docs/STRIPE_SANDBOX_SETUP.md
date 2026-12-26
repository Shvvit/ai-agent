# Legacy Stripe Sandbox notes — deprecated

**Do not use this document to configure new payments.** Astra's selected provider is PayPal. New cloud checkout requests use the PayPal Sandbox adapter in api/paypal_gateway.py; the legacy Stripe adapter is retained only to recognize historical records.

Current PayPal implementation details and the required Sandbox configuration are documented in [Project treasury and payment readiness](PROJECT_TREASURY_PAYMENTS.md).

No PayPal credentials have been configured, no external Sandbox checkout has been exercised, the Cloud backend is not deployed, and Live payments remain disabled. Do not send secrets through chat or commit them to Git.

The old Stripe configuration steps are intentionally removed to prevent accidental activation of the wrong provider.
