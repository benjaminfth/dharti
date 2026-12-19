# Dharti implementation agreement

Planning only until team approval. Read README, relevant docs, your task list, local instructions and existing code before edits. Build an integrated farm rental workflow in Django, PostgreSQL, server-rendered templates and small same-origin JS. One app per owner, no microservices, SPA rewrite, runtime AI or new infrastructure.

- A owns desk, config, shared commands, migrations coordination, contracts and integration wiring. B owns field, base UI, ops and integration tests. C owns ledger, demo and reconciliation. Follow docs/developer-ownership.md exactly. Route changes outside your area through the owner.
- Use Python snake_case, explicit services, thin views and forms, scoped query functions and pure Decimal calculations. Avoid unrelated refactoring. Do one ticket per branch. Sync main every 60–90 minutes.
- Use docs/openapi.yaml, request version checks, typed errors, CSRF, named sessions and role plus object checks. Changes require agreement and a contract update before code.
- One transaction under gate for local writes, replay token and audit event. No provider calls under lock. No side-effectful GET. Never bypass the gate in operational admin actions. Only generate your app migrations. No floats for money, no mutable balance totals and no destructive resets.
- Use synthetic records, environment secrets, joined allowlisted WhatsApp contact and test-only Razorpay. Never send messages or initiate external transactions without explicit human authorization. Do not log PII, upload photos publicly or embed keys.
- Read docs/testing-strategy.md. Run affected tests, check migrations and verify changed screens. Test failures and duplicate actions. Preserve any unrelated changes.
- Done requires acceptance evidence, reviewed diff, integration with green main and documented limitations. Record architecture changes in docs/architecture-decisions.md via A. List commands run, results, missing functionality and untested paths. Never claim success without evidence.

## Phone delivery after approval

Read ADR 05, mobile-integration and mobile-screen-inventory. Same Django origin and role-scoped HTML for desk and operator PWA. B alone owns mobile foundation, navigation, tokens, components, manifest and forms.js. A owns auth, flow and OpenAPI. C owns quote arithmetic and Cash. Keep feature JS small and namespaced, use snake_case wire fields and accessible native controls. No client pricing, persistent drafts, secrets, offline queue or permission shortcuts. Freeze contract with all consumers before edits. Run PostgreSQL replay tests and both cross-client journeys on a real device, report missing platforms. Follow roadmap promotion gates.
