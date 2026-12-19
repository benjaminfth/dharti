# A05 · Shared posting flow

Act as Developer 1 (A) in Dharti. Complete only this P0 ticket on `a/A05-posting-flow`. Preserve unrelated changes and sync main every 60–90 minutes.

**Needs** A04, B04 interface

**Handoff** H7.5 preview and H9 posting · B04/B05

**Requirements** R11, R12, R30

**Deliverable** Wire preview and gated finish, recheck scope and complete request

## Before editing

Read README.md, AGENTS.md, desk/AGENTS.md, tasks/developer-1.md and the relevant requirements. Check `git status --short`, existing code and prerequisite handoffs. State intended paths. Follow docs/developer-ownership.md, docs/testing-strategy.md and docs/24-hour-roadmap.md.

Use approved docs/architecture-decisions.md. Keep one Django modular monolith, PostgreSQL, React desktop and same-origin REST. Preserve C’s operator HTML, mobile/ ownership and device QA. Check docs/openapi.yaml, docs/api-contracts.md and docs/mobile-contract-fixtures.md. Agree changes with consumers and have A publish them before dependent code. Consult docs/domain-model.md and docs/database-schema.md for rules.

Own desk/, shared/, config/, templates/, static/shared/, ops/, integration/test_desk.py, root runtime, contracts and integration wiring. Only generate desk migrations. Call B’s services for field and ledger changes.

## Work

1. Agree typed service signatures with B early. Route read-only preview to B’s validation and pricing functions with persisted terms.
2. Coordinate finish in shared/flows.py. Use B’s prevalidated evidence, recheck scope and running state under gate, call B’s signing, meter, wage and posting services and A’s request completion within one transaction.
3. Include the original image digest in replay identity. Keep field and ledger row writes in B’s services.

## Acceptance

**Ticket criterion** — Inject posting failure with B at H9, no partial facts

Verify preview creates no event. Inject failure after charge insertion with B and verify the running request, job and meter remain unchanged with no signed evidence, wage, charge or success event. Retry twice for one completed request and one bill.

Run affected tests on PostgreSQL, `python manage.py check` and `python manage.py makemigrations --check --dry-run`. Use docs/deployment.md for setup. Build and inspect changed React screens, including failure states. Record any unavailable checks.

## Guardrails and handoff

Use scoped session access, CSRF, snake_case fields, typed errors and server-side Decimal math. Gate local business writes with version checks where defined, replay and audit in one transaction. Keep GET read-only and remote I/O outside locks. Use synthetic data and environment secrets. Never send messages, initiate external transactions or deploy without explicit human authorization.

Review the diff and report paths, exact commands and results, failure and duplicate cases, integration status, missing evidence and next owner. Keep mocks distinct from live proof. Require review and green main before marking done.
