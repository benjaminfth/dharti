# Developer 1 · Desk, web foundation and infrastructure

Edit desk/, shared/, config/, templates/, static/shared/, ops/, integration/test_desk.py, root runtime and contract files. Follow [ownership](../docs/developer-ownership.md), [delivery gates](../docs/24-hour-roadmap.md) and [verification](../docs/testing-strategy.md). Minutes include focused tests. Handoff times include integration windows. All tickets below are P0.

| Ticket | Level | Min | Complexity | Needs | Requirements | Deliverable | Acceptance |
|---|---|---|---|---|---|---|---|
| A01 · Contract and access | P0 | 60 | M | H0 | R29, R33 | Confirm v1.1, FK names, HTTPS host and consented sandbox access | Publish approved examples and provider gaps |
| A02 · Runtime and authentication | P0 | 120 | H | A01 | R29, R30 | Bootstrap config, login variants, session, CSRF, gate helper and errors | H3 login and protected empty Work shell via temporary URL binding until B03, reject forgery |
| A03 · Desk schema and seed | P0 | 60 | H | A02 | R01, R02, R03, R30 | Migrate gate, users, directory, requests and slots | Fresh DB and stable reseed of 41 by H4 |
| A04 · Reservation and start flow | P0 | 120 | H | A03, B03 for live start | R06, R07, R08, R10 | Validate complete bundle, leave, FIFO and travel, wire reserve and begin | H6 assigned start, reject shared asset and stale version |
| A05 · Shared posting flow | P0 | 60 | H | A04, B04 interface | R11, R12, R30 | Wire preview and gated finish, recheck scope and complete request | Inject posting failure with B at H9, no partial facts |
| A06 · Desktop base and host | P0 | 90 | M | A02 | R29, R31 | Base template, tokens, desktop helper, host config, health and backup | Desktop form works, HTTPS or labelled loopback |
| A07 · Intake and conversions | P0 | 90 | M | A03,A06 | R01, R02, R03 | Combined lead, registry, plot and queue form | Recover missed call, reuse field, reject missing factor |
| A08 · Board and moves | P0 | 90 | H | A04,A07 | R06, R07, R08 | Plain day grid, skip reasons and atomic move | Show five drills and absences, failed move retains bundle |
| A09 · Hindi confirmation | P0 | 120 | H | A04 | R05, R33 | Durable notice send, refresh and uncertain outcome handling | With authorisation verify joined phone delivery and stale suppression |
| A10 · Integrity and release checks | P0 | 60 | H | A08,A09 | R29, R30 | Race two PostgreSQL connections, verify replay, role checks and restore plan | One winner, rollback and no leaked records |

Budget 14.5 focused hours. Report changed paths, commands, negative tests, evidence and gaps per ticket. A missed live gate stays open even when fixtures pass.
