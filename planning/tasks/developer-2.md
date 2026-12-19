# Developer 2 · Field, ledger and Razorpay Test

Own field/, ledger/, their migrations, integration/ tests and demo/ financial evidence. Own server validation, scoped Work and Cash data, pricing, React billing screens and Razorpay Test.

Use the [roadmap](../docs/24-hour-roadmap.md) for ordering. P1 is deferred unless promoted. Estimates exclude additional React setup and integration review.

| Ticket | Priority | Min | Needs | Refs | Implementation | Acceptance |
|---|---|---|---|---|---|---|
| B01 · Field contract and fixtures | P0 | 60 | - | R31 | Supply assignment, availability, evidence and error examples for A and C | Show assigned and hidden jobs and meter 100 example |
| B02 · Field services and forms | P0 | 90 | B01 | R10,R11 | Prepare field models, validators and scoped Work context from frozen keys | Reject decreasing readings, idle above elapsed and missing assent |
| B04 · Field migration and assigned start | P0 | 60 | B02,A03 | R10 | Apply field schema and link assigned operator to reserved request | Different operator denied, duplicate start blocked |
| B05 · Sign visit | P0 | 60 | B04 | R10,R11 | Close job with private photo and assent via shared flow with B19 posting | Integration fixture signs and rolls back on posting error |
| B07 · Field integration tests | P0 | 60 | B05,B13,B19 | R10,R31 | Run real reservation through signed posting with A and supply fixture IDs to C | Failure after charge insertion rolls back all facts. Replay leaves one wage and charge |
| B08 · Fuel receipts | P1 | 60 | B05 | R13 | Add repeated fills and link machine automatically | Two fills counted once each |
| B09 · Counter custody | P1 | 90 | B05 | R14,R15 | Checkout and return tagged assets, show overdue and refund | Three days late, damage ₹250, repeat return denied |
| B10 · Fault queue | P1 | 90 | B05 | R19,R20 | Quarantine machine, close interrupted work and call dispatch | Alert visible, repair cannot auto-rebook |
| B11 · Maintenance and stock | P1 | 90 | B10 | R17,R18 | Add threshold list, service action and signed parts movements | Flag 80 overdue, race last spare and prevent negative |
| B13 · Scoped quote endpoint | P0 | 90 | B02,B16,A13 | R11,R31 | Validate running assignment, CSRF and measurement input. Call shared preview with no replay event | Closed job conflicts. Preview does not mutate any records |
| B15 · Razorpay readiness | P0 | 60 | - | R34 | Check availability of test credentials and hosted checkout. Supply payment examples to A | Record gaps without exposing secrets. Create a test order only with explicit authorization |
| B16 · Quote engine | P0 | 90 | B15 | R12,R22 | Build Decimal pricing fixtures and draft ledger models | Verify hourly, area, group and rounding examples |
| B17 · Statement prototype | P0 | 60 | B16 | R22,R32 | Render a React statement from fixed job DTO and mock receipts | Hours, acres and INR on print preview |
| B18 · Checkout adapter | P0 | 60 | B16 | R23,R34 | Implement test-only order and SDK verification against fixtures | Reject wrong currency, signature and noncaptured success |
| B19 · Posting migration and hook | P0 | 60 | B17,B04 | R12,R32 | Migrate ledger, post work and accrue gross wage once using shared flow | Signed visit produces one charge on replay |
| B20 · Collections and bill | P0 | 90 | B19,B27 | R22,R23 | Implement scoped cash, UPI and farmer statement | ₹3,000 less ₹1,000 leaves ₹2,000, duplicate UPI denied |
| B21 · Test checkout UI | P0 | 90 | B18,B20 | R34 | Wire order reservation, handler verification and pending state | Capture simulated ₹500, replay once, no real keys |
| B22 · Credit and village totals | P0 | 60 | B20 | R23,R32 | Set mandi date and calculate village exposure | ₹1,500 closing due equals statement |
| B23 · Tool and wage postings | P1 | 60 | B19,B09 | R16,R25 | Post base, late and settle accrued wages | ₹600 + ₹900, gross four hours paid once |
| B24 · Owner dashboard | P1 | 90 | B22 | R27,R28 | Aggregate separate facts with idle machines and CSV filters | Reconcile totals across today, week and season |
| B25 · Reminders and obligations | P1 | 60 | B22 | R24,R26 | Show daily reminder actions and EMI and subsidy transitions | Paid reminder gone, ₹20 lakh basis gives ₹8 lakh |
| B26 · Collection safety review | P0 | 60 | B21 | R32,R34 | Race receipt, check unknown order and evidence trace | No double posting or unverified credit |
| B27 · Quote and cash contracts | P0 | 60 | B16 | R12,R23 | Supply WorkQuote and own-charge Cash contexts to C. Implement server scope for operator cash | Preview equals posting and forged UPI is denied |
