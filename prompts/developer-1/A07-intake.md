# A07 · Intake and conversions

Act as Developer 1 (A) in Dharti. Complete only this P0 ticket on `a/A07-intake`. Preserve unrelated changes and sync main every 60–90 minutes.

**Needs** A03,A06

**Handoff** H11 · A08

**Requirements** R01, R02, R03

**Deliverable** Combined lead, registry, plot and queue form

## Before editing

Read README.md, AGENTS.md, desk/AGENTS.md, tasks/developer-1.md and the relevant requirements. Check `git status --short`, existing code and prerequisite handoffs. State intended paths. Follow docs/developer-ownership.md, docs/testing-strategy.md and docs/24-hour-roadmap.md.

Use approved docs/architecture-decisions.md. Keep one Django modular monolith, PostgreSQL, React desktop and same-origin REST. Preserve C’s operator HTML, mobile/ ownership and device QA. Check docs/openapi.yaml, docs/api-contracts.md and docs/mobile-contract-fixtures.md. Agree changes with consumers and have A publish them before dependent code. Consult docs/domain-model.md and docs/database-schema.md for rules.

Own desk/, shared/, config/, templates/, static/shared/, ops/, integration/test_desk.py, root runtime, contracts and integration wiring. Only generate desk migrations. Call B’s services for field and ledger changes.

## Work

1. Build React intake and scoped REST search for callbacks, farmers and plots. Capture a missed call without a name and keep separate arrivals for a shared phone.
2. Link a confirmed farmer and reusable plot. Snapshot original area, unit, verified factor and six-place acreage. Queue with crop, service, timing, travel, version and server rate.
3. Show server field errors in place and refresh the queue after success.

## Acceptance

**Ticket criterion** — Recover missed call, reuse field, reject missing factor

Recover a missed call into a queued request. Reuse the plot. Verify 12 bigha × 0.25 stays 3.000000 acres after a factor change. Reject missing factor, mismatched farmer and duplicate submission effects.

Run affected tests on PostgreSQL, `python manage.py check` and `python manage.py makemigrations --check --dry-run`. Use docs/deployment.md for setup. Build and inspect changed React screens, including failure states. Record any unavailable checks.

## Guardrails and handoff

Use scoped session access, CSRF, snake_case fields, typed errors and server-side Decimal math. Gate local business writes with version checks where defined, replay and audit in one transaction. Keep GET read-only and remote I/O outside locks. Use synthetic data and environment secrets. Never send messages, initiate external transactions or deploy without explicit human authorization.

Review the diff and report paths, exact commands and results, failure and duplicate cases, integration status, missing evidence and next owner. Keep mocks distinct from live proof. Require review and green main before marking done.
