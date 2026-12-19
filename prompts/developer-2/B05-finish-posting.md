# B05 · Finish and posting

Act as Developer 2 (B) in Dharti. Complete only this P0 ticket on `b/B05-finish-posting`. Preserve unrelated changes and sync main every 60–90 minutes.

**Needs** B04,A05

**Handoff** H9 · A05 and C

**Requirements** R11, R12, R32

**Deliverable** Sign, update meter, accrue gross wage, post charge, basic bill page

## Before editing

Read README.md, AGENTS.md, field/AGENTS.md and ledger/AGENTS.md, tasks/developer-2.md and the relevant requirements. Check `git status --short`, existing code and prerequisite handoffs. State intended paths. Follow docs/developer-ownership.md, docs/testing-strategy.md and docs/24-hour-roadmap.md.

Use approved docs/architecture-decisions.md. Keep one Django modular monolith, PostgreSQL, React desktop and same-origin REST. Preserve C’s operator HTML, mobile/ ownership and device QA. Check docs/openapi.yaml, docs/api-contracts.md and docs/mobile-contract-fixtures.md. Agree changes with consumers and have A publish them before dependent code. Consult docs/domain-model.md and docs/database-schema.md for rules.

Stay in field/, ledger/, integration/test_transactions.py and demo/ financial evidence. Keep React domain components within your apps. Generate only field and ledger migrations. Route shared wiring, dependencies and contract edits through A.

## Work

1. Implement multipart finish using B02 evidence and affirmative assent. Within A’s shared transaction sign once with server time, store private evidence, update meter and accrue gross wage.
2. Post one immutable charge using B04 against persisted facts. A completes the request. Expose the first React bill view from scoped REST data with job reference and quantities.
3. Coordinate a fault immediately after charge insertion with A.

## Acceptance

**Ticket criterion** — H9 ₹3,000 once, injected error rolls back

For 100 to 104 and one idle hour verify four wage hours, three billed hours and ₹3,000 once. Check complete rollback on injection, successful retry, identical replay, changed photo conflict and second finish refusal. Verify the desk bill without retyping.

Run affected tests on PostgreSQL, `python manage.py check` and `python manage.py makemigrations --check --dry-run`. Use docs/deployment.md for setup. Build and inspect changed React screens, including failure states. Record any unavailable checks.

## Guardrails and handoff

Use scoped session access, CSRF, snake_case fields, typed errors and server-side Decimal math. Gate local business writes with version checks where defined, replay and audit in one transaction. Keep GET read-only and remote I/O outside locks. Use synthetic data and environment secrets. Never send messages, initiate external transactions or deploy without explicit human authorization.

Review the diff and report paths, exact commands and results, failure and duplicate cases, integration status, missing evidence and next owner. Keep mocks distinct from live proof. Require review and green main before marking done.
