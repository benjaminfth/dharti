# B02 · Field schema and validation

Act as Developer 2 (B) in Dharti. Complete only this P0 ticket on `b/B02-field-validation`. Preserve unrelated changes and sync main every 60–90 minutes.

**Needs** B01

**Handoff** H3 draft · A03 before migration

**Requirements** R10, R11

**Deliverable** Draft models, measurements, assignment query and image validation

## Before editing

Read README.md, AGENTS.md, field/AGENTS.md and ledger/AGENTS.md, tasks/developer-2.md and the relevant requirements. Check `git status --short`, existing code and prerequisite handoffs. State intended paths. Follow docs/developer-ownership.md, docs/testing-strategy.md and docs/24-hour-roadmap.md.

Use approved docs/architecture-decisions.md. Keep one Django modular monolith, PostgreSQL, React desktop and same-origin REST. Preserve C’s operator HTML, mobile/ ownership and device QA. Check docs/openapi.yaml, docs/api-contracts.md and docs/mobile-contract-fixtures.md. Agree changes with consumers and have A publish them before dependent code. Consult docs/domain-model.md and docs/database-schema.md for rules.

Stay in field/, ledger/, integration/test_transactions.py and demo/ financial evidence. Keep React domain components within your apps. Generate only field and ledger migrations. Route shared wiring, dependencies and contract edits through A.

## Work

1. Draft field machine and job models against agreed desk keys. Add assignment queries and validate meter, idle and acreage with Decimal. Separate preview inputs from required finish assent and image.
2. Follow docs/architecture.md and reject uploads above 5 MiB or 12 MP. Validate the decoded format. Decode and re-encode JPEG/PNG privately, strip metadata and preserve original digest for replay. Process before acquiring gate.
3. Prepare tests while A builds runtime. Leave the initial field migration for B03.

## Acceptance

**Ticket criterion** — Reject backward reading, invalid idle, missing assent and unsafe file

Accept 100 to 104 with idle 1 and three acres. Reject backwards readings, idle 4 or 5, zero acres, missing assent, disguised HTML, oversized and corrupt images. Confirm private bytes and metadata never appear in lists.

Run affected tests on PostgreSQL, `python manage.py check` and `python manage.py makemigrations --check --dry-run`. Use docs/deployment.md for setup. Build and inspect changed React screens, including failure states. Record any unavailable checks.

## Guardrails and handoff

Use scoped session access, CSRF, snake_case fields, typed errors and server-side Decimal math. Gate local business writes with version checks where defined, replay and audit in one transaction. Keep GET read-only and remote I/O outside locks. Use synthetic data and environment secrets. Never send messages, initiate external transactions or deploy without explicit human authorization.

Review the diff and report paths, exact commands and results, failure and duplicate cases, integration status, missing evidence and next owner. Keep mocks distinct from live proof. Require review and green main before marking done.
