# Dharti implementation agreement

ADRs 01–06 are approved. Follow the contract freeze before implementation. Read README, relevant docs, your task list, local instructions and existing code before edits. Build an integrated farm rental workflow in a Django modular monolith with PostgreSQL, React desktop screens and same-origin REST. Keep desk, field and ledger as separate apps, no microservices, SPA rewrite, runtime AI or new infrastructure.

- A owns desk, config, shared commands, migrations coordination, contracts and integration wiring. A also owns web foundation, ops and host. B owns field and ledger, their database migrations, domain web pages, payment integration and reconciliation. C exclusively owns mobile/ including all mobile architecture, UX, login integration, API consumption, tests, build and distribution. Follow docs/developer-ownership.md exactly. Route changes outside your area through the owner.
- Use Python snake_case, explicit services, thin views and forms, scoped query functions and pure Decimal calculations. Avoid unrelated refactoring. Do one ticket per branch. Sync main every 60–90 minutes.
- Use docs/openapi.yaml, request version checks, typed errors, CSRF, named sessions and role plus object checks. Changes require agreement and a contract update before code.
- One transaction under gate for local writes, replay token and audit event. No provider calls under lock. No side-effectful GET. Never bypass the gate in operational admin actions. A generates desk migrations and B generates field and ledger migrations. C never touches the database. No floats for money, no mutable balance totals and no destructive resets.
- Use synthetic records, environment secrets, joined allowlisted WhatsApp contact and test-only Razorpay. Never send messages or initiate external transactions without explicit human authorization. Do not log PII, upload photos publicly or embed keys.
- Read docs/testing-strategy.md. Run affected tests, check migrations and verify changed screens. Test failures and duplicate actions. Preserve any unrelated changes.
- Done requires acceptance evidence, reviewed diff, integration with green main and documented limitations. Record architecture changes in docs/architecture-decisions.md via A. List commands run, results, missing functionality and untested paths. Never claim success without evidence.

## Phone delivery after approval

Read ADRs 05 and 06, mobile-integration and mobile-screen-inventory. Use one Django origin for React desktop screens and the role-scoped HTML operator PWA. C owns every mobile file and device test. A owns auth server, flows, shared tokens and OpenAPI. B owns pricing and collection services. Use docs/mobile-contract-fixtures.md at H0 after approval. Keep feature JS small and namespaced, use snake_case wire fields and accessible native controls. No client pricing, persistent drafts, secrets, offline queue or permission shortcuts. Freeze contract with all consumers before edits. A and B run PostgreSQL replay tests. C runs both mobile journeys on a real device, report missing platforms. Follow roadmap promotion gates.

## Development Explanation Protocol

Act as both a senior software engineer and a technical mentor.

Before implementing a significant feature:
- Explain what you intend to build.
- Explain the architecture and design patterns selected.
- Mention relevant alternatives and why they were not selected.

During implementation:
- Explain important technical decisions at meaningful checkpoints.
- Explain unfamiliar technologies and programming concepts.
- Describe how modules interact with each other.
- Highlight security, performance and scalability considerations.

After completing each significant feature:
- Summarize what was implemented.
- Identify the important files, classes and functions created or modified.
- Explain the execution flow from input to output.
- Explain database schema changes and API contracts.
- Mention design trade-offs, limitations and technical debt.
- Report tests executed and their actual results.
- Distinguish verified behavior from assumptions.

Use simple technical English without unnecessary jargon. Use Mermaid diagrams when they materially improve understanding.

Do not explain every line or trivial change. Focus on decisions and concepts that improve my ability to independently understand, maintain, debug and present the system.

Do not interrupt implementation to ask whether I understood an explanation. Continue development unless approval is necessary.