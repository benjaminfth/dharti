# A08 · Board and moves

Act as Developer 1 (A) in Dharti. Complete only this P0 ticket on `a/A08-board-moves`. Preserve unrelated changes and sync main every 60–90 minutes.

**Needs** A04,A07

**Handoff** H14 board and H15 real UI review

**Requirements** R06, R07, R08

**Deliverable** Plain day grid, skip reasons and atomic move

## Before editing

Read README.md, AGENTS.md, desk/AGENTS.md, tasks/developer-1.md and the relevant requirements. Check `git status --short`, existing code and prerequisite handoffs. State intended paths. Follow docs/developer-ownership.md, docs/testing-strategy.md and docs/24-hour-roadmap.md.

Use approved docs/architecture-decisions.md. Keep one Django modular monolith, PostgreSQL, React desktop and same-origin REST. Preserve C’s operator HTML, mobile/ ownership and device QA. Check docs/openapi.yaml, docs/api-contracts.md and docs/mobile-contract-fixtures.md. Agree changes with consumers and have A publish them before dependent code. Consult docs/domain-model.md and docs/database-schema.md for rules.

Own desk/, shared/, config/, templates/, static/shared/, ops/, integration/test_desk.py, root runtime, contracts and integration wiring. Only generate desk migrations. Call B’s services for field and ledger changes.

## Work

1. Render a React day grid from scoped REST data with IST times, five drills, two absences, travel blocks, queue rank and skip reasons. Surface overruns and unavailable resources.
2. Wire reserve, hold, release, cancellation and moves through A04. Exclude own slots during a move and keep the original request ID. Supersede notices only on committed changes.
3. Repeat the H6 reservation from the real board and verify desk refresh after start.

## Acceptance

**Ticket criterion** — Show five drills and absences, failed move retains bundle

Exercise an older eligible request, a held one, a valid move and a conflicting rain move. Check original slots and notice survive failure, successful retry produces one change and stale actions refresh safely.

Run affected tests on PostgreSQL, `python manage.py check` and `python manage.py makemigrations --check --dry-run`. Use docs/deployment.md for setup. Build and inspect changed React screens, including failure states. Record any unavailable checks.

## Guardrails and handoff

Use scoped session access, CSRF, snake_case fields, typed errors and server-side Decimal math. Gate local business writes with version checks where defined, replay and audit in one transaction. Keep GET read-only and remote I/O outside locks. Use synthetic data and environment secrets. Never send messages, initiate external transactions or deploy without explicit human authorization.

Review the diff and report paths, exact commands and results, failure and duplicate cases, integration status, missing evidence and next owner. Keep mocks distinct from live proof. Require review and green main before marking done.
