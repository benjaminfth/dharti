# Approved architecture decisions

## ADR 01 · Shape

Ratings are relative engineering estimates. Speed, parallelism, maintainability, ERP fit and scale favour high. Integration, testing effort, deployment effort and risk favour low.

| Style | Speed | Parallel | Integration | Maintain | Tests | Deploy | ERP | Scale | Risk |
|---|---|---|---|---|---|---|---|---|---|
| Traditional monolith | H | L | M | L | M | L | H | M | M |
| Modular monolith | H | H | L | H | L | L | H | M | L |
| Layers across features | M | L | M | M | M | L | H | M | M |
| Full clean architecture | L | M | M | H | M | L | H | M | H |
| Vertical slices | H | H | M | H | L | L | H | M | L |
| Microservices | L | H | H | M | H | H | M | H | H |
| Event-driven services | L | M | H | M | H | H | M | H | H |

Use a modular monolith with desk, field and ledger as separate Django apps in one release. One transaction resolves the most dangerous failure, a signed job without its bill. A small service layer keeps business logic testable. Full ports and adapters, independent deployments and asynchronous business events would consume integration time. Revisit when distinct teams or throughput justify it.

## ADR 02 · Stack

Use React for the desktop frontend and same-origin Django REST endpoints for its data and commands. Keep Django sessions, CSRF, server validation and PostgreSQL. Serve the built assets with the Django release. Preserve the operator PWA under ADRs 05–06.

The existing HTML page contracts remain the baseline for operator navigation. A and B must agree desktop JSON reads and build integration at A01/B01, with C reviewing shared interfaces. A publishes the agreed contract in OpenAPI before implementation. Earlier desktop template examples describe screen content only.

| Choice | Benefit | Effort and trap | Alternative |
|---|---|---|---|
| Python 3.12, Django 5.2 LTS, REST | Built-in users, forms, ORM and pages | Low for experienced team, watch timezone conversion | ASP.NET Core MVC |
| PostgreSQL 16, psycopg, Django ORM | Decimal, constraints and row locks | Medium setup, test on same engine | Existing managed Postgres |
| Django sessions and Groups | Same origin, simple roles | Low, object checks still needed | Identity cookies |
| React, local CSS and same-origin REST | Shared desktop UI and typed server errors | Allow time for bundling, API reads and integration | Django templates |
| URL filters, server state, Django Forms | One authority for validation | Low, stale screens need refresh | HTMX partials |
| ORM aggregates, CSS bars, CSV and print | Offline friendly | Medium, beware join duplication | Chart.js if already bundled |
| Pillow, private binary storage | Atomic photo and visit | Medium, DB growth | Private object storage later |
| Django TestCase and TransactionTestCase, phone smoke | Low tooling, real locks | Medium, independent DB connections | pytest-django |
| Gunicorn on one HTTPS host with Postgres | One release | Medium, host access must exist | Local laptop |
| Twilio WhatsApp Sandbox and Razorpay Python SDK + Standard Checkout | Real phone proof, simulated money | High account and connectivity risk | Manual handoff and simulated cash degrade coverage |
| No AI at runtime | Deterministic pricing and booking | Manual transcription remains | Voice transcription later |

## ADR 03 · Integrity and integration

Serialize business writes through one gate. Scope is ten operators and a small desk. Revisit after measuring contention. Use a database outbox and explicit send/status actions, no Redis or worker. For Razorpay use browser success handler and server verification, no public webhook in the sprint. Interrupted sessions require reconciliation. Keep receipts and charges append-only. A consolidated statement avoids a second balance or invoice lifecycle.

## ADR 04 · Cut line

P0 is approved. Treat P1 as a ranked queue with visible omissions if time slips. No production launch, live money, auto dial capture, full accounting, GPS optimizer, automated payroll transfer or claim filing.

## ADR 05 · Online operator PWA and one preview operation

Use the same Django origin, a focused operator layout and an installable manifest. No worker or durable drafts. A pure preview POST keeps measurements out of URLs and pricing in ledger before assent. Retain existing finish inputs and all web consumers. See [comparison and implementation boundaries](mobile-architecture.md) and [protocol](mobile-integration.md). Reconsider native delivery only with evidence of mandatory managed distribution, persistent offline capture or unavailable hardware access.

## ADR 06 · Dedicated mobile ownership

Developer 3 owns the online operator PWA from design through device verification and distribution. Developer 3 also owns WhatsApp integration inside Django under desk/whatsapp/. Keep provider secrets on the server. Developer 1 owns booking and durable notice persistence. Developer 2 owns field and ledger. See [ownership](developer-ownership.md).

## Proposed change for C07
Use Meta Cloud API in desk/whatsapp with desk-owned durable intake. See [integration review](whatsapp.md). Replacing Twilio and enabling runtime AI change the approved scope. Keep AI disabled pending an agent contract and review.
