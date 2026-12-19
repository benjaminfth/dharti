# A02 · Runtime and authentication

Act as Developer 1 (A) in Dharti. Complete only this P0 ticket on `a/A02-runtime-auth`. Preserve unrelated changes and sync main every 60–90 minutes.

**Needs** A01

**Handoff** H3 · B and C

**Requirements** R29, R30

**Deliverable** Bootstrap config, login variants, session, CSRF, gate helper and errors

## Before editing

Read README.md, AGENTS.md, desk/AGENTS.md, tasks/developer-1.md and the relevant requirements. Check `git status --short`, existing code and prerequisite handoffs. State intended paths. Follow docs/developer-ownership.md, docs/testing-strategy.md and docs/24-hour-roadmap.md.

Use approved docs/architecture-decisions.md. Keep one Django modular monolith, PostgreSQL, React desktop and same-origin REST. Preserve C’s operator HTML, mobile/ ownership and device QA. Check docs/openapi.yaml, docs/api-contracts.md and docs/mobile-contract-fixtures.md. Agree changes with consumers and have A publish them before dependent code. Consult docs/domain-model.md and docs/database-schema.md for rules.

Own desk/, shared/, config/, templates/, static/shared/, ops/, integration/test_desk.py, root runtime, contracts and integration wiring. Only generate desk migrations. Call B’s services for field and ledger changes.

## Work

1. Bootstrap Python 3.12, Django 5.2, PostgreSQL, settings, URL includes, tests and the agreed React build skeleton. Discover C’s templates and assets. Provide a protected empty Work response until B03.
2. Implement named sessions, CSRF, logout, role routing, generic login errors and typed API errors. The optional client=operator hint selects presentation only.
3. Provide the shared transaction helper with gate 1 locked before decision reads, actor/token/digest replay, atomic event and fail-closed behavior until A03 provides the gate.

## Acceptance

**Ticket criterion** — H3 login and protected empty Work shell via temporary URL binding until B03, reject forgery

Exercise successful login, wrong password, invalid hint, forged role, missing CSRF, expired session and logout. Verify protected Work and build output. Schedule real gate checks against A03.

Run affected tests on PostgreSQL, `python manage.py check` and `python manage.py makemigrations --check --dry-run`. Use docs/deployment.md for setup. Build and inspect changed React screens, including failure states. Record any unavailable checks.

## Guardrails and handoff

Use scoped session access, CSRF, snake_case fields, typed errors and server-side Decimal math. Gate local business writes with version checks where defined, replay and audit in one transaction. Keep GET read-only and remote I/O outside locks. Use synthetic data and environment secrets. Never send messages, initiate external transactions or deploy without explicit human authorization.

Review the diff and report paths, exact commands and results, failure and duplicate cases, integration status, missing evidence and next owner. Keep mocks distinct from live proof. Require review and green main before marking done.
