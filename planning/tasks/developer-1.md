# Developer 1 · Desk, shared runtime and React foundation

Own desk/, config/, shared/, root dependencies, templates/, static/shared/, ops/, desk migrations, OpenAPI and integration wiring. Reserve desk/whatsapp/ for C. Own booking notices and gated persistence only.

Use the [roadmap](../docs/24-hour-roadmap.md) for ordering. P1 is deferred unless promoted. Estimates exclude additional React setup and integration review.

## Delivery plan

Each ticket gets its own branch. A00 covers local tooling and empty Django packages only. Keep the contract review ahead of application code. The parts group related work. Follow the ticket dependencies below when scheduling parallel work.

| Part | Tickets | Exit check |
|---|---|---|
| 1 · Local setup | A00 | Follow Local setup in the root README, repeat migrations and verify rollback in PostgreSQL |
| 2 · Contracts | A01 with B01 and C | Record agreement on React builds, JSON reads, roles, foreign keys, mobile contexts and notices. Validate OpenAPI examples |
| 3 · Shared runtime and data | A02 → A03 | Verify login, role denial, gated rollback, schema and repeatable seed |
| 4 · Desktop and sessions | A14 after A02, A13 after A02 and B16 | Verify built assets, CSRF, expiry, role navigation and quote preview. Extend Docker build inputs for the agreed assets |
| 5 · Booking and notices | A04 → A07 → A05 | Prove resource exclusion, unique notice claims and the reserve-to-bill journey with B and C |
| 6 · Dispatch | A06 → A08 | Recover intake, enforce queue order and preserve reservations on failed moves |
| 7 · Integration and recovery | A11, A15 | Verify permissions and replay with B, restore a separate database and record hosting limits |
| 8 · Deferred features | A09, A10 → A12 | Only if promoted, verify deals, weather holds, disruption recovery and reminder eligibility |

## Ticket details

| Ticket | Priority | Min | Needs | Refs | Implementation | Acceptance |
|---|---|---|---|---|---|---|
| A01 · Freeze React and REST contracts | P0 | 60 | - | R29 | Agree React build, REST reads, FK names, roles, mobile contexts and notice interface with B and C. Publish OpenAPI and examples before code | Validate P0 examples including request 41, notice states and typed failures |
| A02 · Bootstrap shared runtime | P0 | 90 | A01 | R29,R30 | Create temporary shell, settings, routes, login, group checks, command gate and error helper | Smoke anonymous denial and signed-in page, force rollback |
| A03 · Desk migrations and seed | P0 | 60 | A02 | R01,R02,R03 | Create desk tables, gate, users, fields, slots and fixture 41 | Fresh migrate and verify identical reseed |
| A04 · Bundle validator | P0 | 60 | A03 | R06,R08 | Implement intervals, exact kinds and leave, guard active work | Race shared tractor with two connections, one commit |
| A05 · Wire first full transaction | P0 | 60 | A04,A07 | R08,R12 | Connect reserve, start and finish through shared flows to posting | Run real DB lifecycle with B and C fixtures |
| A06 · Inbox and queue form | P0 | 90 | A05,A14 | R01,R02,R03 | Persist phone first, search farmer, convert field, complete intake | Refresh missed call, reuse plot and reject unknown factor |
| A07 · Booking outbox and persistence | P0 | 90 | A03,A04 | R05,R30 | Enqueue one notice per request, version and kind in the booking transaction. Expose scoped read, atomic claim, stale suppression and audited result services to C | Rollback leaves no notice. Concurrent claims have one winner. Cancelled and superseded notices cannot be claimed |
| A08 · Board and rain moves | P0 | 90 | A06,A07 | R06,R07,R08 | Render free intervals, enforce feasible FIFO and atomic replace | Reject cousin, retain old slot on failed move |
| A09 · Deals and holds | P1 | 60 | A08 | R04,R09 | Add group rate link and weather release action | Show 20 separate rows with stable rank |
| A10 · Recovery and reaper | P1 | 60 | A08 | R20,R21 | Add disrupted queue and completion hooks and change messages | Three affected requests, single follow-up on retry |
| A11 · Guard and replay audit | P0 | 60 | A08 | R29,R30 | Review flow permissions and concurrent changes with B | Deny forged IDs and replay same key |
| A12 · Reminder and fault eligibility | P1 | 60 | A10,B25 | R20,R24 | Connect reminder and fault events to gated outbox eligibility for C | Cleared bills and obsolete promises cannot be claimed |
| A13 · Session lifecycle and quote wiring | P0 | 30 | A02,B16 | R29,R31 | Configure no-store, expiry, role landing and shared preview flow | Expired session fails, valid preview creates no event |
| A14 · React shell and host | P0 | 60 | A02 | R10,R31 | Build React shell, accessible shared controls, CSRF and retry helper, static build, HTTPS and health check | Build assets, verify role navigation and expired session. Record HTTPS or loopback limits |
| A15 · Deployment recovery | P0 | 60 | A14,B07 | R29,R31 | Rehearse private backup restore in a separate database and verify role smoke | Time local login without WAN and verify restored counts |

## Owner administration

| Ticket | Scope | Evidence |
|---|---|---|
| A16 | Employee directory, creation and initial owner command | Replay creates one account and operator |
| A17 | Fixed role assignment, activation and profile edits | Deny self changes and protect assigned work |
| A18 | Password changes, reset and sessions | Old sessions lose access, temporary credentials require rotation |
| A19 | Operator leave | Reject overlaps and release once |
| A20 | Equipment registry | Validate codes and protect busy resources |
| A21 | Village conversion factors | Earlier plots retain their snapshot |
| A22 | Business identity and standard rates | Only future intake uses new terms |
| A23 | Audit view | Owner-only, paged and free of payloads |
| A24 | Equipment types | Owner can manage a shared equipment catalog while existing resource roles and bookings retain their behavior. See the [configuration backlog](business-configuration.md). |
