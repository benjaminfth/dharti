# Dharti Agri Rentals · 24-hour build plan

**Decision requested** — approve an online operator PWA sharing a Django modular monolith, PostgreSQL, three vertical owners, live Hindi WhatsApp Sandbox messages and Razorpay Test Mode. This repository contains planning documents only. No app, running deployment, credentials or completed provider tests are included.

The most valuable proof is one farmer’s story. Recover a missed call, reserve scarce resources fairly, show the real phone confirmation, record four meter hours with one stuck hour, and explain a ₹3,000 bill and ₹1,500 remaining balance. Tool and harvest side cases stay in the backlog. The standalone original brief is absent here. Check the six-scene requirements transcription against it before approval.

[Operator architecture](docs/mobile-architecture.md) · [Screens](docs/mobile-screen-inventory.md) · [Shared API and recovery](docs/mobile-integration.md) · [Installation](docs/mobile-deployment.md) · [Diagram index](docs/diagrams/README.md)

## Reading order

1. [Requirements and acceptance](docs/requirements.md) · [Scope and estimates](docs/scope.md) · [Decisions and alternatives](docs/architecture-decisions.md)
2. [System diagrams and security](docs/architecture.md) · [Domain policy](docs/domain-model.md) · [Database](docs/database-schema.md) · [API guide](docs/api-contracts.md) · [OpenAPI](docs/openapi.yaml)
3. [Page map](docs/ui-ux.md) · [Owners](docs/developer-ownership.md) · [Dependencies](docs/dependency-map.md) · [Roadmap](docs/24-hour-roadmap.md) · [Git and repository](docs/git-strategy.md)
4. [Tests and fixtures](docs/testing-strategy.md) · [Deployment and integrations](docs/deployment.md) · [Risk register](docs/risk-register.md) · [Demo and judge questions](docs/demo-plan.md)

| Owner | Assignment | Start after approval |
|---|---|---|
| A | Intake, fair dispatch, messaging, shared contracts | [Tickets](tasks/developer-1.md) · [Prompt](prompts/developer-1.md) |
| B | Mobile execution, tools, fleet, visual shell and release | [Tickets](tasks/developer-2.md) · [Prompt](prompts/developer-2.md) |
| C | Statements, test checkout, owner insights and pitch | [Tickets](tasks/developer-3.md) · [Prompt](prompts/developer-3.md) |

## Feasibility review · decision pending

| Before | Proposed |
|---|---|
| Responsive operator form and generic phone menu | Online PWA with Work and Cash, optional home-screen install |
| Estimate required without a preview route | One additive read-only quote, same ledger pricing and finish transaction |
| Test client acceptable at H6 | Real phone and desk refresh target at H6 |
| 42.5 focused hours targeting all P1 | 33.5 core, 35 maximum with install and fuel. [57.5–59 active hours](docs/developer-ownership.md) including review and release |

A separate binary is unjustified. The browser supports the required file and assent workflow. A hybrid shell adds origin and build work without a required capability. Three experienced developers can plausibly demonstrate the reduced path in 24 hours with prepared accounts. Delivering all six scenes is unrealistic. B has little margin early, especially if hosting fails. H6 depends on A’s auth and schema, B’s phone form and C’s quote and posting. Both layouts use identical services and one database. Preview requires no persistence. The contract is a design proposal awaiting executable verification.

The operator can demonstrate seeded work independently against a running server. The last eight hours protect QA, deployment, rehearsal and contingency. Cut fuel, then installation, before reducing core proof. Deferred work includes tool custody, breakdown and reaper automation, group holds, workshop stock, detailed reports, exports, reminders and commitments. See [scope](docs/scope.md).

| Planning assessment | /10 | Main constraint |
|---|---|---|
| Feasibility | 6 | H6 has little slack and provider access is unverified |
| Parallelisation | 7 | Independent domain work converges on ordered migrations |
| Maintainability | 8 | One client contract and modular services, shared gate limits scale |
| Security | 7 | Scoped sessions and private evidence, shared phones and limited revocation |
| Business correctness | 7 | Atomic posting, pending local policy decisions and manual recovery |
| Competitiveness | 7 | Measurable handoff and test payment, reduced scene coverage |

**Next decision** — confirm brief, billing assumptions, supported handset, sandbox consent, test accounts and host. Approve ADR 05, v1.1 and scope before implementation. Then freeze H1, authenticate H3, prove the H6 round trip, verify providers H10, review P0 H12, freeze H16, lock H20 and rehearse by H22. [Execution plan](docs/24-hour-roadmap.md).
