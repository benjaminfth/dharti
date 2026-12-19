# B01 · Field and ledger contracts

Act as Developer 2 (B) in Dharti. Complete only this P0 ticket on `b/B01-contracts`. Preserve unrelated changes and sync main every 60–90 minutes.

**Needs** H0

**Handoff** H1 · A01 and C01

**Requirements** R10, R12, R34

**Deliverable** Review fixture shapes, test keys and checkout access

## Before editing

Read README.md, AGENTS.md, field/AGENTS.md and ledger/AGENTS.md, tasks/developer-2.md and the relevant requirements. Check `git status --short`, existing code and prerequisite handoffs. State intended paths. Follow docs/developer-ownership.md, docs/testing-strategy.md and docs/24-hour-roadmap.md.

Use approved docs/architecture-decisions.md. Keep one Django modular monolith, PostgreSQL, React desktop and same-origin REST. Preserve C’s operator HTML, mobile/ ownership and device QA. Check docs/openapi.yaml, docs/api-contracts.md and docs/mobile-contract-fixtures.md. Agree changes with consumers and have A publish them before dependent code. Consult docs/domain-model.md and docs/database-schema.md for rules.

Stay in field/, ledger/, integration/test_transactions.py and demo/ financial evidence. Keep React domain components within your apps. Generate only field and ledger migrations. Route shared wiring, dependencies and contract edits through A.

## Work

1. Prepare B’s proposed field and ledger JSON examples for React Work status, Bills, Collections, print and checkout. Include roles, pagination, money strings, empty states and errors.
2. Check operator Work, quote, finish and Cash examples with C. Agree FK names, Ack IDs, service signatures, asset entry points and migration order with A. Give A the contract changes for publication.
3. Check test-key availability and account access without exposing values or making orders. Flag build or schedule gaps.

## Acceptance

**Ticket criterion** — Confirm examples with A, report missing credentials

Trace request 41 through assigned start, ₹3,000 quote, signed charge, ₹1,000 cash and ₹500 test receipt to ₹1,500 due. Record expected IDs and errors, outstanding decisions and test access status. Check A’s published examples before dependent code.

Compare the agreed examples with docs/openapi.yaml and record the validator and results. No application build is required for this contract ticket.

## Guardrails and handoff

Use scoped session access, CSRF, snake_case fields, typed errors and server-side Decimal math. Gate local business writes with version checks where defined, replay and audit in one transaction. Keep GET read-only and remote I/O outside locks. Use synthetic data and environment secrets. Never send messages, initiate external transactions or deploy without explicit human authorization.

Review the diff and report paths, exact commands and results, failure and duplicate cases, integration status, missing evidence and next owner. Keep mocks distinct from live proof. Require review and green main before marking done.
