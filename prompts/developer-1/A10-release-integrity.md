# A10 · Integrity and release checks

Act as Developer 1 (A) in Dharti. Complete only this P0 ticket on `a/A10-release-integrity`. Preserve unrelated changes and sync main every 60–90 minutes.

**Needs** A08,A09

**Handoff** H17 freeze · H18–20 release checks

**Requirements** R29, R30

**Deliverable** Race two PostgreSQL connections, verify replay, role checks and restore plan

## Before editing

Read README.md, AGENTS.md, desk/AGENTS.md, tasks/developer-1.md and the relevant requirements. Check `git status --short`, existing code and prerequisite handoffs. State intended paths. Follow docs/developer-ownership.md, docs/testing-strategy.md and docs/24-hour-roadmap.md.

Use approved docs/architecture-decisions.md. Keep one Django modular monolith, PostgreSQL, React desktop and same-origin REST. Preserve C’s operator HTML, mobile/ ownership and device QA. Check docs/openapi.yaml, docs/api-contracts.md and docs/mobile-contract-fixtures.md. Agree changes with consumers and have A publish them before dependent code. Consult docs/domain-model.md and docs/database-schema.md for rules.

Own desk/, shared/, config/, templates/, static/shared/, ops/, integration/test_desk.py, root runtime, contracts and integration wiring. Only generate desk migrations. Call B’s services for field and ledger changes.

## Work

1. Use independent PostgreSQL connections with a barrier to contest one tractor, then one operator and one drill. Include adjacent slots and a failed move.
2. Exercise replay, changed digest, rollback, missing gate, CSRF and role/object isolation across React reads and commands. Review B’s posting integration.
3. Check migration graph, seed stability, static build, host health and restore into an isolated database. Record release blockers and fallback in ops/.

## Acceptance

**Ticket criterion** — One winner, rollback and no leaked records

Require one winner and one conflict per collision, no duplicate event, no private record leaks and no partial writes. Report the tested SHA, restore evidence, H6/H9/H11/H14 gaps and unresolved release risks.

Run affected tests on PostgreSQL, `python manage.py check` and `python manage.py makemigrations --check --dry-run`. Use docs/deployment.md for setup. Build and inspect changed React screens, including failure states. Record any unavailable checks.

## Guardrails and handoff

Use scoped session access, CSRF, snake_case fields, typed errors and server-side Decimal math. Gate local business writes with version checks where defined, replay and audit in one transaction. Keep GET read-only and remote I/O outside locks. Use synthetic data and environment secrets. Never send messages, initiate external transactions or deploy without explicit human authorization.

Review the diff and report paths, exact commands and results, failure and duplicate cases, integration status, missing evidence and next owner. Keep mocks distinct from live proof. Require review and green main before marking done.
