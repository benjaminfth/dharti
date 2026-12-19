# B03 · Work and start

Act as Developer 2 (B) in Dharti. Complete only this P0 ticket on `b/B03-work-start`. Preserve unrelated changes and sync main every 60–90 minutes.

**Needs** B02, A03 for migration

**Handoff** H5 Work and H6 start · A03/A04

**Requirements** R10, R29

**Deliverable** Prepare scoped Work and desk status contexts, migrate field after desk, link start

## Before editing

Read README.md, AGENTS.md, field/AGENTS.md and ledger/AGENTS.md, tasks/developer-2.md and the relevant requirements. Check `git status --short`, existing code and prerequisite handoffs. State intended paths. Follow docs/developer-ownership.md, docs/testing-strategy.md and docs/24-hour-roadmap.md.

Use approved docs/architecture-decisions.md. Keep one Django modular monolith, PostgreSQL, React desktop and same-origin REST. Preserve C’s operator HTML, mobile/ ownership and device QA. Check docs/openapi.yaml, docs/api-contracts.md and docs/mobile-contract-fixtures.md. Agree changes with consumers and have A publish them before dependent code. Consult docs/domain-model.md and docs/database-schema.md for rules.

Stay in field/, ledger/, integration/test_transactions.py and demo/ financial evidence. Keep React domain components within your apps. Generate only field and ledger migrations. Route shared wiring, dependencies and contract edits through A.

## Work

1. Prepare scoped assignment and active-job queries while waiting for A03. Generate field migration after desk, seed machine readings and provide read-only availability to A.
2. Supply C’s Work context and React desktop status data. Filter operator before pagination, defer photos and check query counts. Coordinate removal of A’s temporary binding.
3. Implement the start command via A’s shared flow. Recheck version, assigned operator, reservation window, resource availability and current meter. Snapshot the correct powered machine and attachment.

## Acceptance

**Ticket criterion** — H6 other operator denied and one valid start

Show request 41 only to the assigned operator among two operators. Reject foreign, stale, out-of-window and low-meter starts. Verify a valid start and exact replay leave one running job and refreshed desk status.

Run affected tests on PostgreSQL, `python manage.py check` and `python manage.py makemigrations --check --dry-run`. Use docs/deployment.md for setup. Build and inspect changed React screens, including failure states. Record any unavailable checks.

## Guardrails and handoff

Use scoped session access, CSRF, snake_case fields, typed errors and server-side Decimal math. Gate local business writes with version checks where defined, replay and audit in one transaction. Keep GET read-only and remote I/O outside locks. Use synthetic data and environment secrets. Never send messages, initiate external transactions or deploy without explicit human authorization.

Review the diff and report paths, exact commands and results, failure and duplicate cases, integration status, missing evidence and next owner. Keep mocks distinct from live proof. Require review and green main before marking done.
