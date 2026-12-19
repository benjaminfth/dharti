# Developer 2 · Field, ledger and financial web

Edit field/, ledger/, integration/test_transactions.py and demo/ financial evidence. Follow [ownership](../docs/developer-ownership.md), [delivery gates](../docs/24-hour-roadmap.md) and [verification](../docs/testing-strategy.md). Minutes include focused tests. Handoff times include integration windows. All tickets below are P0.

| Ticket | Level | Min | Complexity | Needs | Requirements | Deliverable | Acceptance |
|---|---|---|---|---|---|---|---|
| B01 · Field and ledger contracts | P0 | 60 | M | H0 | R10, R12, R34 | Review fixture shapes, test keys and checkout access | Confirm examples with A, report missing credentials |
| B02 · Field schema and validation | P0 | 120 | H | B01 | R10, R11 | Draft models, measurements, assignment query and image validation | Reject backward reading, invalid idle, missing assent and unsafe file |
| B03 · Work and start | P0 | 120 | H | B02, A03 for migration | R10, R29 | Prepare scoped Work and desk status contexts, migrate field after desk, link start | H6 other operator denied and one valid start |
| B04 · Quote and ledger migration | P0 | 90 | H | B03 | R12, R32 | Migrate ledger, implement Decimal quote and read-only operation | H7.5 hourly and area previews, no side effects |
| B05 · Finish and posting | P0 | 90 | H | B04,A05 | R11, R12, R32 | Sign, update meter, accrue gross wage, post charge, basic bill page | H9 ₹3,000 once, injected error rolls back |
| B06 · Cash and statements | P0 | 120 | H | B05 | R22, R23 | Scoped collection context, cash and UPI, consolidated printable bill | H11 ₹2,000 after cash, reject operator UPI and reused references |
| B07 · Test checkout | P0 | 150 | H | B06 | R34 | Desk order and checkout, SDK verification and review hold | ₹500 test capture once, reject wrong amount, order and signature |
| B08 · Credit and village totals | P0 | 60 | M | B06 | R23, R32 | Mandi terms and grouped outstanding on bills page | ₹1,500 remaining matches village |
| B09 · Reconciliation and races | P0 | 90 | H | B07,B08 | R23, R30, R32, R34 | Concurrent receipts, duplicate finish, unknown payment and fixture audit | Block overpayment and unverified credit, reconcile ledger |

Budget 15 focused hours. Report changed paths, commands, negative tests, evidence and gaps per ticket. A missed live gate stays open even when fixtures pass.
