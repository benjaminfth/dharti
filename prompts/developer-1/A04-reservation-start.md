# A04 · Reservation and start flow

Act as Developer 1 (A) in Dharti. Complete only this P0 ticket on `a/A04-reservation-start`. Preserve unrelated changes and sync main every 60–90 minutes.

**Needs** A03, B03 for live start

**Handoff** H6 · B03 and C

**Requirements** R06, R07, R08, R10

**Deliverable** Validate complete bundle, leave, FIFO and travel, wire reserve and begin

## Before editing

Read README.md, AGENTS.md, desk/AGENTS.md, tasks/developer-1.md and the relevant requirements. Check `git status --short`, existing code and prerequisite handoffs. State intended paths. Follow docs/developer-ownership.md, docs/testing-strategy.md and docs/24-hour-roadmap.md.

Use approved docs/architecture-decisions.md. Keep one Django modular monolith, PostgreSQL, React desktop and same-origin REST. Preserve C’s operator HTML, mobile/ ownership and device QA. Check docs/openapi.yaml, docs/api-contracts.md and docs/mobile-contract-fixtures.md. Agree changes with consumers and have A publish them before dependent code. Consult docs/domain-model.md and docs/database-schema.md for rules.

Own desk/, shared/, config/, templates/, static/shared/, ops/, integration/test_desk.py, root runtime, contracts and integration wiring. Only generate desk migrations. Call B’s services for field and ledger changes.

## Work

1. Implement A’s request transitions and reservation service. Validate version, exact service bundle, eligibility, leave, availability from B, time window and buffered half-open intervals in IST.
2. Apply FIFO by creation time then ID among compatible requests. Write all slots, version change and pending confirmation together. Expose begin through shared flows for B’s assigned start.
3. Use an authenticated desk request before board UI exists. Reserve 41 and confirm the assigned start through B03 and desk refresh.

## Acceptance

**Ticket criterion** — H6 assigned start, reject shared asset and stale version

Reject stale version, missing bundle member, shared tractor, absent operator and an eligible older request. Allow adjacent buffered intervals. Verify exact retry makes one promise and one notice. Record H6 integration separately from isolated tests.

Run affected tests on PostgreSQL, `python manage.py check` and `python manage.py makemigrations --check --dry-run`. Use docs/deployment.md for setup. Build and inspect changed React screens, including failure states. Record any unavailable checks.

## Guardrails and handoff

Use scoped session access, CSRF, snake_case fields, typed errors and server-side Decimal math. Gate local business writes with version checks where defined, replay and audit in one transaction. Keep GET read-only and remote I/O outside locks. Use synthetic data and environment secrets. Never send messages, initiate external transactions or deploy without explicit human authorization.

Review the diff and report paths, exact commands and results, failure and duplicate cases, integration status, missing evidence and next owner. Keep mocks distinct from live proof. Require review and green main before marking done.
