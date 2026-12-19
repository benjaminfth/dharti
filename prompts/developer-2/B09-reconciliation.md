# B09 · Reconciliation and races

Act as Developer 2 (B) in Dharti. Complete only this P0 ticket on `b/B09-reconciliation`. Preserve unrelated changes and sync main every 60–90 minutes.

**Needs** B07,B08

**Handoff** H17 freeze · H18–20 financial smoke

**Requirements** R23, R30, R32, R34

**Deliverable** Concurrent receipts, duplicate finish, unknown payment and fixture audit

## Before editing

Read README.md, AGENTS.md, field/AGENTS.md and ledger/AGENTS.md, tasks/developer-2.md and the relevant requirements. Check `git status --short`, existing code and prerequisite handoffs. State intended paths. Follow docs/developer-ownership.md, docs/testing-strategy.md and docs/24-hour-roadmap.md.

Use approved docs/architecture-decisions.md. Keep one Django modular monolith, PostgreSQL, React desktop and same-origin REST. Preserve C’s operator HTML, mobile/ ownership and device QA. Check docs/openapi.yaml, docs/api-contracts.md and docs/mobile-contract-fixtures.md. Agree changes with consumers and have A publish them before dependent code. Consult docs/domain-model.md and docs/database-schema.md for rules.

Stay in field/, ledger/, integration/test_transactions.py and demo/ financial evidence. Keep React domain components within your apps. Generate only field and ledger migrations. Route shared wiring, dependencies and contract edits through A.

## Work

1. Run barrier-synchronized PostgreSQL transactions on independent connections for competing full receipts, repeated finish, duplicate provider verification and cash against a held attempt.
2. Check unknown provider outcomes remain blocked for reconciliation. Review A’s gate and run the integrated fresh-seed workflow with rollback and replay.
3. Reconcile job, meter, wage, charge, receipts, terms, printed statement and village projection. Record sanitized financial evidence in demo/.

## Acceptance

**Ticket criterion** — Block overpayment and unverified credit, reconcile ledger

Require one signed job, one wage, one ₹3,000 charge, two verified fixture receipts totaling ₹1,500 and ₹1,500 due. Prove no negative balances, duplicate facts or unsupported credits. Separate manual provider gaps and C’s device evidence from DB results.

Run affected tests on PostgreSQL, `python manage.py check` and `python manage.py makemigrations --check --dry-run`. Use docs/deployment.md for setup. Build and inspect changed React screens, including failure states. Record any unavailable checks.

## Guardrails and handoff

Use scoped session access, CSRF, snake_case fields, typed errors and server-side Decimal math. Gate local business writes with version checks where defined, replay and audit in one transaction. Keep GET read-only and remote I/O outside locks. Use synthetic data and environment secrets. Never send messages, initiate external transactions or deploy without explicit human authorization.

Review the diff and report paths, exact commands and results, failure and duplicate cases, integration status, missing evidence and next owner. Keep mocks distinct from live proof. Require review and green main before marking done.
