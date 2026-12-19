# A · Developer 1 · desk

All rows assigned to developer 1. Minutes include focused tests. Work in listed order within a milestone, moving unblocked rows ahead of blocked ones. Same milestone across letters runs in parallel. Dependency column names required merges or local prerequisites. Use [handoff fixtures](../docs/dependency-map.md) before merge.

Affected paths for every row are desk/models.py and migrations for persistence, services.py and queries.py for rules, views.py, forms.py, urls.py, templates/desk/ and static/desk/ for screens, tests/test_<ticket>.py for evidence. Only touch the subset required. Shared exceptions follow [ownership](../docs/developer-ownership.md). Requirement numbers refer to [pass conditions](../docs/requirements.md).

**Done for every row** means the stated acceptance test passes, negative cases run, any affected contract change reviewed, patch integrated on green main and evidence or remaining gaps recorded. Do not mark blocked tests as passed.

| ID and deliverable | Priority | Min | Needs | Refs | Implementation | Acceptance test |
|---|---|---|---|---|---|---|
| A01 · Freeze contracts and check WhatsApp | P0 | 60 | - | R29 | Confirm schema, roles and handset consent. Join sandbox and test Hindi with a controlled device | Record receipt or escalate unavailable sender |
| A02 · Bootstrap shared runtime | P0 | 90 | A01 | R29,R30 | Create temporary shell, settings, routes, login, group checks, command gate and error helper | Smoke anonymous denial and signed-in page, force rollback |
| A03 · Desk migrations and seed | P0 | 60 | A02 | R01,R02,R03 | Create desk tables, gate, users, fields, slots and fixture 41 | Fresh migrate and verify identical reseed |
| A04 · Bundle validator | P0 | 60 | A03 | R06,R08 | Implement intervals, exact kinds and leave, guard active work | Race shared tractor with two connections, one commit |
| A05 · Wire first full transaction | P0 | 60 | A04 | R08,R12 | Connect reserve, start and finish through shared flows to posting | Run real DB lifecycle with B and C fixtures |
| A06 · Inbox and queue form | P0 | 90 | A05 | R01,R02,R03 | Persist phone first, search farmer, convert field, complete intake | Refresh missed call, reuse plot and reject unknown factor |
| A07 · Deliver Hindi notice | P0 | 90 | A05 | R05,R33 | Implement deduped outbox, protected send and status refresh | Show phone receipt, failure and stale suppression |
| A08 · Board and rain moves | P0 | 90 | A06,A07 | R06,R07,R08 | Render free intervals, enforce feasible FIFO and atomic replace | Reject cousin, retain old slot on failed move |
| A09 · Deals and holds | P1 | 60 | A08 | R04,R09 | Add group rate link and weather release action | Show 20 separate rows with stable rank |
| A10 · Recovery and reaper | P1 | 60 | A08 | R20,R21 | Add disrupted queue and completion hooks and change messages | Three affected requests, single follow-up on retry |
| A11 · Guard and replay audit | P0 | 60 | A08 | R29,R30 | Review flow permissions and concurrent changes with B | Deny forged IDs and replay same key |
| A12 · Communications sweep | P1 | 60 | A10 | R20,R24 | Connect reminder and fault notices with send filters | Cleared bill and obsolete promise cannot send |
| A13 · Session lifecycle and quote wiring | P0 | 30 | A02,C02 | R29,R31 | Configure no-store, expiry, role landing and shared preview flow | Expired session fails, valid preview creates no event |

P0 11.5 h. A09, A10 and A12 deferred. Follow the revised roadmap for split tickets and gates. Own login, session expiry, CSRF, contract freeze and flow wiring. Verify a desk reservation appears only on the assigned phone.
