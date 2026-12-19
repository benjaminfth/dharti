# Three vertical owners

| Lead | Full-stack responsibility | Exclusive shared files or duties | Time and backup |
|---|---|---|---|
| A · developer 1 | desk/ registry, queue, reservations, outbox, local migrations and UI | config/, manage.py, dependency lock, shared/ including authentication, command protocol, flow wiring, DB config, seed coordinator, root instructions, schema and OpenAPI contracts, merge lead | 11.5 h. Help B reproduce concurrency bugs |
| B · developer 2 | field/ operator, evidence, fuel, tools, faults, parts and local migrations | templates/base.html, static/shared/, shared UI design and fetch helper, ops/, runtime environment, deployment, integration/ test suite and backup | 10.5–12 h. Test phones and rehearse rollback |
| C · developer 3 | ledger/ charges, receipts, test checkout, reports, commitments and local migrations | demo/, demo scenario, fixture values, presentation, reconciliation sign-off and README | 11.5 h. Check Cash and prepare judge questions |

Each owner owns their app's forms, queries, validators, URLs, service contracts, tests and fixture loader. Primary ownership remains as above even when someone assists. A supplies a bare page until B lands the base layout. A owns project shell routing, B alone owns mobile foundation, navigation, API helper, manifest and shared components. A owns mobile authentication and flow. C owns Cash and preview arithmetic. See [paths](mobile-architecture.md). Docs other than those assigned above have A as editor. Each developer owns their ticket file, prompt and module instructions.

```mermaid
flowchart TD
  A[Developer 1 · login] --> Desk[Bookings and live messages]
  A --> Shared[Contracts and orchestration]
  B[Developer 2] --> Field[Work and evidence]
  B --> Shell[Mobile foundation and deployment]
  C[Developer 3] --> Ledger[Quote and Cash]
  C --> Demo[Demo and reconciliation]
  Desk --> Integrated[H6 integrated bill]
  Field --> Integrated
  Ledger --> Integrated
```

Use the [API role and ownership table](api-contracts.md) and [handoffs](dependency-map.md). A verifies no collisions and actual delivery. B verifies evidence, custody and failures on device. C verifies each rupee and provider reference. All attend H3, H6, H10, H12, H16, H20 and H22 checks.

## Capacity decision

A dedicated mobile developer would leave two people covering three transactional domains. Pure vertical ownership maximises autonomy but invites conflicting session and retry handling. Choose hybrid ownership with one shared UI owner and feature delivery inside each domain. No extra team. The [backlogs](../README.md) supply prerequisites and acceptance per ticket.

| Lead | Original P0 / all targeted | Revised P0 / ceiling | Change |
|---|---|---|---|
| A | 11 / 14 | 11.5 / 11.5 | Add A13, remove 3 h P1 |
| B | 9 / 14.5 | 10.5 / 12 | Add B13, retain conditional fuel and install only |
| C | 10.5 / 14 | 11.5 / 11.5 | Add C13, remove 3.5 h P1 |
| Total person-hours | 30.5 / 42.5 | 33.5 / 35 | Focused engineering including ticket tests |

Budget another 2 h per person before freeze for merges and reviews and 6 h each after freeze for QA through rehearsal. Planned active work 57.5–59 person-hours of 72 elapsed person-hours. Balance covers staggered breaks, slippage and final contingency. B is most exposed at H6 and release. C prepares fixtures and runs second-browser checks, A handles provider and session diagnostics. Drop B stretch items before borrowing time.
