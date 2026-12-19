# A01 · Contract and access

Act as Developer 1 (A) in Dharti. Complete only this P0 ticket on `a/A01-contracts`. Preserve unrelated changes and sync main every 60–90 minutes.

**Needs** H0

**Handoff** H1 · B01 and C01

**Requirements** R29, R33

**Deliverable** Confirm v1.1, FK names, HTTPS host and consented sandbox access

## Before editing

Read README.md, AGENTS.md, desk/AGENTS.md, tasks/developer-1.md and the relevant requirements. Check `git status --short`, existing code and prerequisite handoffs. State intended paths. Follow docs/developer-ownership.md, docs/testing-strategy.md and docs/24-hour-roadmap.md.

Use approved docs/architecture-decisions.md. Keep one Django modular monolith, PostgreSQL, React desktop and same-origin REST. Preserve C’s operator HTML, mobile/ ownership and device QA. Check docs/openapi.yaml, docs/api-contracts.md and docs/mobile-contract-fixtures.md. Agree changes with consumers and have A publish them before dependent code. Consult docs/domain-model.md and docs/database-schema.md for rules.

Own desk/, shared/, config/, templates/, static/shared/, ops/, integration/test_desk.py, root runtime, contracts and integration wiring. Only generate desk migrations. Call B’s services for field and ledger changes.

## Work

1. Compare the P0 routes, schema, fixtures and role matrix with B and C. Resolve FK names, versioning, error bodies, Ack IDs and operator template contexts for request 41.
2. Define the React build entry points inside existing owner paths, asset discovery and shared request helper. Specify scoped desktop JSON reads for Desk, Board, Messages, Work status, Bills and Collections, including pagination and error examples. Keep existing operator HTML and commands compatible.
3. After consumer agreement publish the changes in OpenAPI, API guide and examples. Align build instructions and flag schedule impact. Check availability of trusted HTTPS and consented joined Sandbox access without sending anything.

## Acceptance

**Ticket criterion** — Publish approved examples and provider gaps

Parse and validate the specification and check each P0 example against it. Hand off the contract revision, consumer decisions, outstanding gaps and owner for each gap. Distinguish an available account from proven delivery.

Compare the agreed examples with docs/openapi.yaml and record the validator and results. No application build is required for this contract ticket.

## Guardrails and handoff

Use scoped session access, CSRF, snake_case fields, typed errors and server-side Decimal math. Gate local business writes with version checks where defined, replay and audit in one transaction. Keep GET read-only and remote I/O outside locks. Use synthetic data and environment secrets. Never send messages, initiate external transactions or deploy without explicit human authorization.

Review the diff and report paths, exact commands and results, failure and duplicate cases, integration status, missing evidence and next owner. Keep mocks distinct from live proof. Require review and green main before marking done.
