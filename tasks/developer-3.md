# C · Developer 3 · ledger

All rows assigned to developer 3. Minutes include focused tests. Work in listed order within a milestone, moving unblocked rows ahead of blocked ones. Same milestone across letters runs in parallel. Dependency column names required merges or local prerequisites. Use [handoff fixtures](../docs/dependency-map.md) before merge.

Affected paths for every row are ledger/models.py and migrations for persistence, services.py and queries.py for rules, views.py, forms.py, urls.py, templates/ledger/ and static/ledger/ for screens, tests/test_<ticket>.py for evidence. Only touch the subset required. Shared exceptions follow [ownership](../docs/developer-ownership.md). Requirement numbers refer to [pass conditions](../docs/requirements.md).

**Done for every row** means the stated acceptance test passes, negative cases run, any affected contract change reviewed, patch integrated on green main and evidence or remaining gaps recorded. Do not mark blocked tests as passed.

| ID and deliverable | Priority | Min | Needs | Refs | Implementation | Acceptance test |
|---|---|---|---|---|---|---|
| C01 · Razorpay readiness | P0 | 60 | - | R34 | Confirm test credentials, hosted checkout access and test order | Record test order ID or escalate key gap |
| C02 · Quote engine | P0 | 90 | C01 | R12,R22 | Build Decimal pricing fixtures and draft ledger models | Verify hourly, area, group and rounding examples |
| C03 · Statement prototype | P0 | 60 | C02 | R22,R32 | Render line table from fixed job DTO and mock receipts | Hours, acres and INR on print preview |
| C04 · Checkout adapter | P0 | 60 | C02 | R23,R34 | Implement test-only order and SDK verification against fixtures | Reject wrong currency, signature and noncaptured success |
| C05 · Posting migration and hook | P0 | 60 | C03,B04 | R12,R32 | Migrate ledger, post work and accrue gross wage once using shared flow | Signed visit produces one charge on replay |
| C06 · Collections and bill | P0 | 90 | C05 | R22,R23 | Implement scoped cash, UPI and farmer statement | ₹3,000 less ₹1,000 leaves ₹2,000, duplicate UPI denied |
| C07 · Test checkout UI | P0 | 90 | C04,C06 | R34 | Wire order reservation, handler verification and pending state | Capture simulated ₹500, replay once, no real keys |
| C08 · Credit and village totals | P0 | 60 | C07 | R23,R32 | Set mandi date and calculate village exposure | ₹1,500 closing due equals statement |
| C09 · Tool and wage postings | P1 | 60 | C05 | R16,R25 | Post base, late and settle accrued wages | ₹600 + ₹900, gross four hours paid once |
| C10 · Owner dashboard | P1 | 90 | C08 | R27,R28 | Aggregate separate facts with idle machines and CSV filters | Reconcile totals across today, week and season |
| C11 · Reminders and obligations | P1 | 60 | C08 | R24,R26 | Show daily reminder actions and EMI and subsidy transitions | Paid reminder gone, ₹20 lakh basis gives ₹8 lakh |
| C12 · Collection safety review | P0 | 60 | C07 | R32,R34 | Race receipt, check unknown order and evidence trace | No double posting or unverified credit |
| C13 · Quote contract and mobile cash controls | P0 | 60 | C02 | R12,R23 | Map quote DTO and constrain mobile cash form to own charge | Preview equals posting, forged UPI denied |

P0 11.5 h. C09–11 deferred. Follow the revised roadmap for split tickets and gates. Own Decimal quote output, scoped Cash partial and desk payment verification. Reconcile phone receipts against statements. Never expose checkout on operator pages.
