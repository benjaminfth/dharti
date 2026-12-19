# Dharti implementation agreement

ADRs 01–06 are approved. Read README, applicable AGENTS.md files, your tasks, relevant docs and existing code before editing. Use a Django modular monolith with desk, field and ledger, PostgreSQL, React desktop and same-origin REST. Keep the online operator PWA. No runtime AI, microservices or extra infrastructure.

Follow planning/docs/developer-ownership.md. A owns desk, runtime, React foundation, contracts and hosting. B owns field and ledger. C owns mobile/ and desk/whatsapp/ including server integration. C uses A’s notice operations without database access. Route changes through the owner.
- Use Python snake_case, explicit services, thin views and forms, scoped query functions and pure Decimal calculations. Avoid unrelated refactoring. Do one ticket per branch. Sync main every 60–90 minutes.
- Use planning/docs/openapi.yaml, request version checks, typed errors, CSRF, named sessions and role plus object checks. Changes require agreement and a contract update before code.
- One transaction under gate for local writes, replay token and audit event. No provider calls under lock. No side-effectful GET. Never bypass the gate in operational admin actions. Only generate your app migrations. No floats for money, no mutable balance totals and no destructive resets.
- Use synthetic records, environment secrets, joined allowlisted WhatsApp contact and test-only Razorpay. Never send messages or initiate external transactions without explicit human authorization. Do not log PII, upload photos publicly or embed keys.
- Read planning/docs/testing-strategy.md. Run affected tests, check migrations and verify changed screens. Test failures and duplicate actions. Preserve any unrelated changes.
- Done requires acceptance evidence, reviewed diff, integration with green main and documented limitations. Record architecture changes in planning/docs/architecture-decisions.md via A. List commands run, results, missing functionality and untested paths. Never claim success without evidence.

Read ADRs 05–06, mobile-integration and mobile-screen-inventory. Freeze contracts with all consumers before code. No client pricing, persistent drafts, offline queue or secrets. A and B run PostgreSQL replay tests. C verifies both journeys on a real device and reports missing platforms.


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
