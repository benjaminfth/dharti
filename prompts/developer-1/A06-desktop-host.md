# A06 · Desktop base and host

Act as Developer 1 (A) in Dharti. Complete only this P0 ticket on `a/A06-desktop-host`. Preserve unrelated changes and sync main every 60–90 minutes.

**Needs** A02

**Handoff** H9 · A07 and B’s React screens

**Requirements** R29, R31

**Deliverable** Base template, tokens, desktop helper, host config, health and backup

## Before editing

Read README.md, AGENTS.md, desk/AGENTS.md, tasks/developer-1.md and the relevant requirements. Check `git status --short`, existing code and prerequisite handoffs. State intended paths. Follow docs/developer-ownership.md, docs/testing-strategy.md and docs/24-hour-roadmap.md.

Use approved docs/architecture-decisions.md. Keep one Django modular monolith, PostgreSQL, React desktop and same-origin REST. Preserve C’s operator HTML, mobile/ ownership and device QA. Check docs/openapi.yaml, docs/api-contracts.md and docs/mobile-contract-fixtures.md. Agree changes with consumers and have A publish them before dependent code. Consult docs/domain-model.md and docs/database-schema.md for rules.

Own desk/, shared/, config/, templates/, static/shared/, ops/, integration/test_desk.py, root runtime, contracts and integration wiring. Only generate desk migrations. Call B’s services for field and ledger changes.

## Work

1. Build the shared React desktop shell, navigation, tokens, accessible controls and same-origin REST helper. Handle CSRF, retry tokens, typed field errors, expired sessions and stale data. Integrate app-owned bundles.
2. Document clean build and static collection. Configure host settings, DB and gate health check, private backups and a separate restore target. Preserve operator asset discovery.
3. Prepare HTTPS configuration or label loopback limitations. Keep deployment separate from configuration.

## Acceptance

**Ticket criterion** — Desktop form works, HTTPS or labelled loopback

Build from clean dependencies, serve collected assets and submit a keyboard-operated desktop form. Verify validation, duplicate click, session expiry and health 200 versus 503 without leaking details. Report actual host and backup readiness.

Run affected tests on PostgreSQL, `python manage.py check` and `python manage.py makemigrations --check --dry-run`. Use docs/deployment.md for setup. Build and inspect changed React screens, including failure states. Record any unavailable checks.

## Guardrails and handoff

Use scoped session access, CSRF, snake_case fields, typed errors and server-side Decimal math. Gate local business writes with version checks where defined, replay and audit in one transaction. Keep GET read-only and remote I/O outside locks. Use synthetic data and environment secrets. Never send messages, initiate external transactions or deploy without explicit human authorization.

Review the diff and report paths, exact commands and results, failure and duplicate cases, integration status, missing evidence and next owner. Keep mocks distinct from live proof. Require review and green main before marking done.
