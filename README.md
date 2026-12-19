# Dharti Agri Rentals · 24-hour build plan

**Approved architecture** — React desktop, same-origin REST, an online operator PWA and a Django modular monolith with PostgreSQL. Two developers own desktop and server work. A third owns mobile. This repository contains planning documents only. No app, running deployment, credentials or completed provider tests are included.

The most valuable proof is one farmer’s story. Recover a missed call, reserve scarce resources fairly, show the real phone confirmation, record four meter hours with one stuck hour, and explain a ₹3,000 bill and ₹1,500 remaining balance. Tool and harvest side cases stay in the backlog. The standalone original brief is absent here. Check the six-scene requirements transcription against it before approval.

[Operator architecture](docs/mobile-architecture.md) · [Screens](docs/mobile-screen-inventory.md) · [Shared API and recovery](docs/mobile-integration.md) · [Installation](docs/mobile-deployment.md) · [Diagram index](docs/diagrams/README.md)

## Reading order

1. [Requirements and acceptance](docs/requirements.md) · [Scope and estimates](docs/scope.md) · [Decisions and alternatives](docs/architecture-decisions.md)
2. [System diagrams and security](docs/architecture.md) · [Domain policy](docs/domain-model.md) · [Database](docs/database-schema.md) · [API guide](docs/api-contracts.md) · [OpenAPI](docs/openapi.yaml)
3. [Page map](docs/ui-ux.md) · [Owners](docs/developer-ownership.md) · [Dependencies](docs/dependency-map.md) · [Roadmap](docs/24-hour-roadmap.md) · [Git and repository](docs/git-strategy.md)
4. [Tests and fixtures](docs/testing-strategy.md) · [Deployment and integrations](docs/deployment.md) · [Risk register](docs/risk-register.md) · [Demo and judge questions](docs/demo-plan.md)

| Owner | Assignment | Ticket prompts |
|---|---|---|
| A | Desk, shared web, auth, infrastructure and contracts | [Tickets](tasks/developer-1.md) · [Prompt](prompts/developer-1.md) |
| B | Field and ledger APIs, database, billing web and test checkout | [Tickets](tasks/developer-2.md) · [Prompt](prompts/developer-2.md) |
| C | All operator PWA design, development, testing and distribution | [Tickets](tasks/developer-3.md) · [Prompt](prompts/developer-3.md) |

## Feasibility review

Developer 3 starts using the [mock data and interface pack](docs/mobile-contract-fixtures.md). A serves named sessions and B serves scoped data. Developer 3 owns every mobile template, client call and device check. One Django release and PostgreSQL database remain authoritative.

| Previous plan | Revised plan |
|---|---|
| Mobile work split across three domains | Exclusive mobile ownership under mobile/ |
| H6 signed bill | H6 reservation and start, H9 signed bill |
| 33.5 focused hours | 42.5 focused, 61.5 including review and release through rehearsal |

The smaller team on server work makes B the bottleneck. A separate native app or six complete scenes would exceed the budget. Keep browser delivery, drop fuel and dashboard work, combine village totals with Bills and protect the [mandatory workflow](docs/scope.md). Seven hours after server freeze cover release, rehearsal and contingency. Hosting, credentials and actual device behaviour remain unverified.

| Planning assessment | /10 | Main constraint |
|---|---|---|
| Feasibility | 6 | H6 has little slack and provider access is unverified |
| Parallelisation | 7 | Independent domain work converges on ordered migrations |
| Maintainability | 8 | One client contract and modular services, shared gate limits scale |
| Security | 7 | Scoped sessions and private evidence, shared phones and limited revocation |
| Business correctness | 7 | Atomic posting, pending local policy decisions and manual recovery |
| Competitiveness | 7 | Measurable handoff and test payment, reduced scene coverage |

**At kickoff** confirm brief, billing assumptions, supported handset, sandbox consent, test accounts and host. The original estimates exclude React build setup and desktop REST reads. Recheck the schedule at A01/B01. Freeze agreed contracts by H1, authenticate H3, prove the H6 round trip, sign and bill H9, verify providers and freeze mobile H14, review core H15, freeze server H17, lock H20 and rehearse by H22. [Execution plan](docs/24-hour-roadmap.md).
