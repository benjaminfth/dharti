# Risk-based verification

A seeds directory, resources and reservations. B adds machine, job, fault and tool fixtures. B supplies financial fixtures and reconciled expectations. Use a controllable clock and relative dates. All data fictitious except the consented number configured at runtime. Backend business tests stub SDK boundaries only. C may use the [fixture pack](mobile-contract-fixtures.md) for isolated mobile tests. A and B assert template context separately. C performs all phone checks, A and B verify desktop and database outcomes. Separate test-mode provider smoke requires human consent.

## Fixtures

Use 40 villages and 1,200 generated farmer records for search. Seed 8 tractors, 5 drills, 2 combines, 2 reapers, 10 operators (2 absent), plus assumed 4 rotavators, 6 sprayers and 2 pumps. Prepare 20 group requests in a five-day window and 40 same-morning tool requests. Add dispatcher, mechanic and owner accounts. Seed active and idle machines, a combine at 580 with service due at 500, zero belts and minimum two. Prepare monsoon scenario with Ram, a field in Simrol, and an older lead. Keep overdue, interruption and reporting control fixtures in separate villages or fresh DBs.

## Automated checks

| Risk and level | Exercise | Required outcome |
|---|---|---|
| A unit · area | Fixture-only factor 0.25 × 12 bigha, change factor, try missing factor | 3.000000 acres persists, unverified entry rejected |
| A integration · race | Two real PostgreSQL connections, barrier before commands, same tractor then same operator and drill | One reservation and one conflict. Adjacent buffered boundaries pass |
| A integration · fairness | Older eligible request, held older one, two absences, failed rain move | Eligible wins, hold reason visible, old slot retained, no duplicate notice |
| B unit · readings | Initial 100, final 104, idle 1. Try backwards, idle 5 or no assent | Three billable hours, invalid jobs stay open |
| B security · evidence | Another operator, bad CSRF, oversized photo, HTML disguised as JPEG | Access denied, rejected image, no charge or leaked photo |
| B unit · tariffs | Three hours, three acres, group ₹850/ac, combine three acres, 1.234565 h at ₹1,000 | ₹3,000, ₹2,700, ₹2,550, ₹6,000 and ₹1,234.57 respectively when input precision permits |
| B integration · atomicity | Throw after charge insert then replay normal finish twice | First rollback retains running job. Retry leaves one signed visit, charge and wage |
| B integration · counter | Issue June 1, due June 3, return June 6 with ₹250 damage | ₹600 base, ₹900 late, ₹750 refund. No deposit revenue. Repeat or parallel checkout denied |
| B integration · incident | Break combine with three queued promises, repair and finish replacement twice | Mechanic alert, three downstream notices plus active farmer, no auto-restore, one reaper |
| B integration · inventory | Receive one belt, two simultaneous issues | One success, zero remaining, reorder alert |
| B integration · collections | Two competing full payments, duplicate reference, excessive partial and wrong actor | No negative balance or duplicate, operator restricted to own cash |
| B integration · Razorpay | Wrong signature, order, amount or currency, authorized only, lost response, duplicate capture | Zero credit for all invalid or uncertain outcomes, exactly one for verified capture |
| A integration · provider | Unjoined contact, send timeout, retry, delivered SID and cleared due | No unintended send, uncertain never auto-retried, cleared reminder suppressed |
| B unit · owner | ₹3,000 billed, two fills ₹300 and ₹200, wage 4 × ₹150, no service | ₹1,900 contribution even after ₹1,500 collected. Idle machine present |
| B integration · period | IST midnight, Monday, season boundary, older unpaid charge and paid EMI | No double inclusion, opening debt retained, EMI excluded from operating cost |
| A+B · authorisation | Anonymous, operator on export, dispatcher on wage pay, missing CSRF | 401 or 403, scoped records hidden, no changes |

## Manual release gate

- [ ] Start from fresh migration and seed twice. Confirm stable counts and no real outbound calls.
- [ ] C tests at 360px. Capture photo, refresh assignment, test slow submission and recovery. Check Hindi glyphs on actual handset.
- [ ] Run [demo](demo-plan.md) in two role sessions and record provider references privately. Confirm test label on screen and print.
- [ ] Validate CSV and print totals against statement. Confirm no private phone numbers in exported machine summary.
- [ ] Disconnect network, verify pending state, local fallback and restore. Log pass, failure or untested with commit SHA and owner.

Block release for duplicate promise, leaked data, fabricated payment, lost signed work or an unreconciled core example. Log P1 misses separately. No application tests have run during planning.

## Cross-client release evidence

Run the [setup test and drift commands](deployment.md) against PostgreSQL first. Use separate sessions, CSRF enforcement enabled, no business service mocks. Run P1 rows only for promoted tickets. B05 still tests gross wage accrual. Use separate fixtures for tests requiring deferred features. C records SHA, device, time, IDs, expected vs observed totals and missing paths privately. Never capture credentials, faces or contact details.

| Lead / gate | Exercise | Required result |
|---|---|---|
| C H3 login / H15 regression | Wrong password, valid operator login, forged role, missing CSRF, expire then logout and Back | Generic error, scoped 200, 403, 403, 401 on protected request, no restored private view |
| C H6 web → phone | Reserve fixture 41 via desk command, refresh Work in two operator sessions. Use stale version then current version | Assigned phone alone sees version. Old start conflicts or is hidden. Correct version starts once |
| C H9 phone → web | Quote, assent and finish the started job. B reloads bill and verifies print by H11 | 100→104, idle 1, three acres yield ₹3,000 once. Same job ID, desk retypes zero fields |
| C H12–14 | Try corrupt, huge, >12 MP, HEIC then valid JPEG and PNG. Deny camera, use picker. Edit during preview | 413/415 or clear picker error, stripped private bytes for success. Stale quote ignored, assent reset |
| C H11–14 | Phone cash ₹1,000, desk verifies ₹500 test capture, refresh both. Try operator UPI and foreign charge | Both show ₹1,500 due, two receipts, illegal writes rejected. B runs provider negatives above |
| A H14 | Reserve, explicitly send authorised Hindi confirmation, refresh SID, simulate timeout | One notice, distinguish delivered from pending. No automatic resend |
| C H12–14 | Cut network before POST then after commit, two taps, replay with changed photo, expire session during cash | No false success, one event per intent, changed digest 409, no blind cash retry |
| C H17–20 | Fresh install or tab on primary handset, secondary OS if available, slow link, keyboard, zoom, Hindi, browser restart and LAN drill | No clipped actions or persisted drafts. Check R31 metrics and record device gaps |
