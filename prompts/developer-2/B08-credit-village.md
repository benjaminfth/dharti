# B08 · Credit and village totals

Act as Developer 2 (B) in Dharti. Complete only this P0 ticket on `b/B08-credit-village`. Preserve unrelated changes and sync main every 60–90 minutes.

**Needs** B06

**Handoff** H15 · B09

**Requirements** R23, R32

**Deliverable** Mandi terms and grouped outstanding on bills page

## Before editing

Read README.md, AGENTS.md, field/AGENTS.md and ledger/AGENTS.md, tasks/developer-2.md and the relevant requirements. Check `git status --short`, existing code and prerequisite handoffs. State intended paths. Follow docs/developer-ownership.md, docs/testing-strategy.md and docs/24-hour-roadmap.md.

Use approved docs/architecture-decisions.md. Keep one Django modular monolith, PostgreSQL, React desktop and same-origin REST. Preserve C’s operator HTML, mobile/ ownership and device QA. Check docs/openapi.yaml, docs/api-contracts.md and docs/mobile-contract-fixtures.md. Agree changes with consumers and have A publish them before dependent code. Consult docs/domain-model.md and docs/database-schema.md for rules.

Stay in field/, ledger/, integration/test_transactions.py and demo/ financial evidence. Keep React domain components within your apps. Generate only field and ledger migrations. Route shared wiring, dependencies and contract edits through A.

## Work

1. Implement desk-only mandi due date and note for outstanding work, defaulting to issue day without terms. Keep terms separate from receipts.
2. Extend React Bills with village filtering and grouped outstanding from the same statement projection. Preaggregate receipts per line, include opening debt and group by field village with farmer fallback for tools.
3. Check an unpaid, a partially paid and a settled line in isolated fixtures.

## Acceptance

**Ticket criterion** — ₹1,500 remaining matches village

Reconcile ₹3,000 less ₹1,000 and ₹500 to ₹1,500 in the single-farmer village fixture. Verify multiple receipts do not multiply charges, changing terms leaves dues intact and operators cannot access village totals.

Run affected tests on PostgreSQL, `python manage.py check` and `python manage.py makemigrations --check --dry-run`. Use docs/deployment.md for setup. Build and inspect changed React screens, including failure states. Record any unavailable checks.

## Guardrails and handoff

Use scoped session access, CSRF, snake_case fields, typed errors and server-side Decimal math. Gate local business writes with version checks where defined, replay and audit in one transaction. Keep GET read-only and remote I/O outside locks. Use synthetic data and environment secrets. Never send messages, initiate external transactions or deploy without explicit human authorization.

Review the diff and report paths, exact commands and results, failure and duplicate cases, integration status, missing evidence and next owner. Keep mocks distinct from live proof. Require review and green main before marking done.
