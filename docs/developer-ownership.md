# Development ownership

## Developer 1 · Desk, shared runtime and React foundation

Own desk/, config/, shared/, root dependencies, templates/, static/shared/, ops/, desk migrations, OpenAPI and integration wiring. Reserve desk/whatsapp/ for C. Own booking notices and gated persistence only. See [tickets](../tasks/developer-1.md).

## Developer 2 · Field, ledger and Razorpay Test

Own field/, ledger/, their migrations, integration/ tests and demo/ financial evidence. Own server validation, scoped Work and Cash data, pricing, React billing screens and Razorpay Test. See [tickets](../tasks/developer-2.md).

## Developer 3 · Operator PWA and WhatsApp integration

Own mobile/ and desk/whatsapp/ exclusively. Implement operator UI, device tests, distribution, WhatsApp server adapter, message endpoints, React Messages controls and provider tests. Use A’s gated notice services. No direct database access or migrations. See [tickets](../tasks/developer-3.md).

## WhatsApp boundary

Developer 3 owns Sandbox readiness, Hindi formatting, Twilio SDK, explicit send and status refresh, uncertain outcomes, tests and authorised delivery evidence. The adapter runs inside Django, separate from mobile assets. A registers C’s routes and dependencies. A commits the deduplicated booking notice with the reservation, checks its current eligibility under the gate and exposes claim, read and result operations. C calls Twilio only after claim commits, then records the outcome through A. B supplies outstanding status for any promoted reminders. Only dispatchers and owners see message actions.

## Collaboration

A publishes agreed contracts before implementation. B supplies field and ledger examples. C supplies mobile and messaging examples. A reviews money changes, B reviews the shared gate, C owns device verification. Each developer owns their task list, prompts and local instructions. Coordinate cross-owner changes through the owner. Use one checkout per session. No app or provider proof exists yet.
