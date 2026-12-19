# B04 · Quote and ledger migration

Act as Developer 2 (B) in Dharti. Complete only this P0 ticket on `b/B04-quote`. Preserve unrelated changes and sync main every 60–90 minutes.

**Needs** B03

**Handoff** H7.5 · A05 and C

**Requirements** R12, R32

**Deliverable** Migrate ledger, implement Decimal quote and read-only operation

## Before editing

Read README.md, AGENTS.md, field/AGENTS.md and ledger/AGENTS.md, tasks/developer-2.md and the relevant requirements. Check `git status --short`, existing code and prerequisite handoffs. State intended paths. Follow docs/developer-ownership.md, docs/testing-strategy.md and docs/24-hour-roadmap.md.

Use approved docs/architecture-decisions.md. Keep one Django modular monolith, PostgreSQL, React desktop and same-origin REST. Preserve C’s operator HTML, mobile/ ownership and device QA. Check docs/openapi.yaml, docs/api-contracts.md and docs/mobile-contract-fixtures.md. Agree changes with consumers and have A publish them before dependent code. Consult docs/domain-model.md and docs/database-schema.md for rules.

Stay in field/, ledger/, integration/test_transactions.py and demo/ financial evidence. Keep React domain components within your apps. Generate only field and ledger migrations. Route shared wiring, dependencies and contract edits through A.

## Work

1. Generate ledger migration after desk and field. Model immutable charges, receipts, wage accruals, terms and test attempts per P0 schema.
2. Write one pure Decimal pricing function for preview and posting. Read agreed rates from server snapshots and round half up once per line to paise.
3. Expose CSRF-protected POST /jobs/{id}/quote/ through A05 for the assigned running job. Return WorkQuote strings without replay key, persistence or event.

## Acceptance

**Ticket criterion** — H7.5 hourly and area previews, no side effects

Assert 100 to 104 less 1 idle yields ₹3,000. Three acres yield ₹2,700 for drill, ₹2,550 at ₹850 and ₹6,000 for combine. Check ₹1,234.565 rounds to ₹1,234.57. Reject client totals, hidden jobs, invalid readings and closed jobs. Compare DB state before and after.

Run affected tests on PostgreSQL, `python manage.py check` and `python manage.py makemigrations --check --dry-run`. Use docs/deployment.md for setup. Build and inspect changed React screens, including failure states. Record any unavailable checks.

## Guardrails and handoff

Use scoped session access, CSRF, snake_case fields, typed errors and server-side Decimal math. Gate local business writes with version checks where defined, replay and audit in one transaction. Keep GET read-only and remote I/O outside locks. Use synthetic data and environment secrets. Never send messages, initiate external transactions or deploy without explicit human authorization.

Review the diff and report paths, exact commands and results, failure and duplicate cases, integration status, missing evidence and next owner. Keep mocks distinct from live proof. Require review and green main before marking done.
