# B07 · Test checkout

Act as Developer 2 (B) in Dharti. Complete only this P0 ticket on `b/B07-test-checkout`. Preserve unrelated changes and sync main every 60–90 minutes.

**Needs** B06

**Handoff** H14 · authorised Test Mode only

**Requirements** R34

**Deliverable** Desk order and checkout, SDK verification and review hold

## Before editing

Read README.md, AGENTS.md, field/AGENTS.md and ledger/AGENTS.md, tasks/developer-2.md and the relevant requirements. Check `git status --short`, existing code and prerequisite handoffs. State intended paths. Follow docs/developer-ownership.md, docs/testing-strategy.md and docs/24-hour-roadmap.md.

Use approved docs/architecture-decisions.md. Keep one Django modular monolith, PostgreSQL, React desktop and same-origin REST. Preserve C’s operator HTML, mobile/ ownership and device QA. Check docs/openapi.yaml, docs/api-contracts.md and docs/mobile-contract-fixtures.md. Agree changes with consumers and have A publish them before dependent code. Consult docs/domain-model.md and docs/database-schema.md for rules.

Stay in field/, ledger/, integration/test_transactions.py and demo/ financial evidence. Keep React domain components within your apps. Generate only field and ledger migrations. Route shared wiring, dependencies and contract edits through A.

## Work

1. Build desk-only React Standard Checkout using the public test key and server order. Reject live keys. Commit a bounded creating attempt and block concurrent collections before creating the INR order in integer paise outside the lock.
2. Persist the order ID. Verify returned order against stored ID and use the SDK with the stored ID. Fetch payment outside the lock and require matching order, amount, INR and captured status.
3. Under gate recheck attempt and balance, post one unique razorpay_test receipt and mark posted. Hold ambiguous results for review. Never store signatures or card data.

## Acceptance

**Ticket criterion** — ₹500 test capture once, reject wrong amount, order and signature

Stub wrong signature, order, currency, amount, authorized-only, lost response and duplicate capture. Verify no unproven credit or second order on replay. With separate authorization prove ₹500 Test Mode capture once and ₹1,500 remaining. Label SDK stub results separately.

Run affected tests on PostgreSQL, `python manage.py check` and `python manage.py makemigrations --check --dry-run`. Use docs/deployment.md for setup. Build and inspect changed React screens, including failure states. Record any unavailable checks.

## Guardrails and handoff

Use scoped session access, CSRF, snake_case fields, typed errors and server-side Decimal math. Gate local business writes with version checks where defined, replay and audit in one transaction. Keep GET read-only and remote I/O outside locks. Use synthetic data and environment secrets. Never send messages, initiate external transactions or deploy without explicit human authorization.

Review the diff and report paths, exact commands and results, failure and duplicate cases, integration status, missing evidence and next owner. Keep mocks distinct from live proof. Require review and green main before marking done.
