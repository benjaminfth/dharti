# From the first missed call to final collection

Source of scope is the supplied Agri Equipment Rental Management System, sections 1–3. Dharti serves about 1,200 farmers in 40 villages near Indore. Soybean sowing compresses demand into days. Wheat harvest creates a second peak. The business needs traceable promises, agreed quantities, reliable custody, and a defensible explanation of cash still due.

The six scene groups below are explicit needs or direct consequences of the brief. Specific controls and thresholds are design choices. Cross-cutting rows are inferred or optional. A = developer 1, B = developer 2, C = developer 3. Rows name the accountable service owner or capability lead. C exclusively delivers all mobile portions, including R10–11, R23, R29–31 and any later mobile extensions. A and B supply server checks. See [scope](scope.md) for levels and [domain](domain-model.md) for handoffs.

| ID | Scene | Capability | Lead | Level | Pass condition |
|---|---|---|---|---|---|
| R01 | Calls | Inbox | A | P0 | Enter call, missed call or voice-note summary with phone alone. Refresh retains an unresolved callback and original arrival time. |
| R02 | Calls | Registry | A | P0 | Find by phone or name and village, distinguish shared phones, capture farmer, field, village, crop, service and requested window. Reuse saved field next season. |
| R03 | Calls | Units | A | P0 | Convert local bigha using confirmed district factor, show source and acres. Reject missing factor. A factor edit leaves prior acres intact. |
| R04 | Calls | Groups | A | P1 | Link twenty separate family requests to one village group with agreed unit price. Each keeps its own field, rank and bill. |
| R05 | Calls | Confirmation | A | P0 | Each successful reservation creates one Hindi message with date, time, service and rate. Staff open it on phone and verify live delivery on a joined WhatsApp phone. |
| R06 | Rain | Capacity | A | P0 | Board shows free intervals and occupied machines, attachments and staff including travel and two absences. Demonstrate five drills limiting eight tractors. |
| R07 | Rain | Fairness | A | P0 | Show timestamp and rank to staff, reject cousin jumping a feasible earlier request and explain skips. Preserve rank on rain move. |
| R08 | Rain | Scheduling | A | P0 | Two simultaneous overlapping assignments sharing any resource yield one winner. Failed move keeps old slot, successful move replaces it and updates farmer. |
| R09 | Rain | Weather | A | P1 | Hold sowing manually pending advisory, then release without losing arrival order. No automatic rain threshold assumed. |
| R10 | Soil | Work | B | P0 | Only assigned operator starts confirmed work on phone, logs start and end meter, actual acres and excluded stuck time. Reject backward readings. |
| R11 | Soil | Evidence | B | P0 | Photo of completed field and on-screen farmer assent to visible measurements required. Reject mutation after sign-off. |
| R12 | Soil | Pricing | B | P0 | Rotavator includes tractor, operator and diesel at ₹1,000/h. Drill with tractor ₹900/ac and combine ₹2,000/ac use actual acres. Respect agreed price, no extra fuel line. |
| R13 | Soil | Fuel | B | P1 | Two refills retain separate litres and costs linked to both job and working machine. Owner can reconcile totals. |
| R14 | Whitefly | Custody | B | P1 | Each tagged sprayer or pump has one open holder, outgoing condition, due date and ₹1,000 deposit. Overdue list identifies farmer and days. |
| R15 | Whitefly | Return | B | P1 | Record incoming condition, late days and assessed damage. Return once, show deduction and refund. Reject second return. |
| R16 | Whitefly | Tool bill | B | P1 | ₹300/day base and separate late line. Three extra days add ₹900 at assumed standard rate. Deposit movements excluded from hire income. |
| R17 | Harvest | Service | B | P1 | Flag service approaching or past meter threshold, including 80 hours overdue. Log service and next due reading. |
| R18 | Harvest | Parts | B | P1 | Show seasonal shortages, record receipt and consumption, prevent negative spare stock even under concurrent issues. |
| R19 | Harvest | Breakdown | B | P1 | Stop assignment, mark machine down, open immediate mechanic alert and list affected downstream reservations. Repair restores eligibility only. |
| R20 | Harvest | Recovery | A | P1 | Notify all affected farmers including three waiting, preserve work evidence and queue position, reassign only after clash check. |
| R21 | Harvest | Reaping | A | P1 | Every completed combine creates exactly one linked queued reaper request for that field. Show follow-up awaiting rate or slot. |
| R22 | Accounts | Statement | B | P0 | One printable farmer bill aggregates outstanding jobs with acres, hours, rates, payments and balance. Farming hire GST zero under brief. |
| R23 | Accounts | Collections | B | P0 | Cash in field and UPI partial receipts reduce dues once. Show remaining credit and agreed mandi due date. No double collection. |
| R24 | Accounts | Reminders | B | P1 | Unpaid due accounts return to the daily Hindi reminder list until cleared. Paid accounts disappear. |
| R25 | Accounts | Wages | B | P1 | Show operator hours, agreed hourly wage and earned amount plus paid status. Reject double settlement. |
| R26 | Accounts | Commitments | B | P1 | Show loan instalments due and paid, and new combine claim at 40% of eligible cost with status. |
| R27 | Accounts | Performance | B | P1 | Today, week and season show machine income, running cost, contribution and busy share including zero-use machines. Group outstanding by village. |
| R28 | Accounts | Sharing | B | P1 | Owner can export the selected figures with period and currency and print. Staff without access cannot export. |
| R29 | Cross-cutting | Access | A | P0 | Named staff login and role checks on every mutation. Cross-operator and unauthenticated attempts fail. |
| R30 | Cross-cutting | Integrity | A | P0 | Forced failure rolls back linked writes. Replay returns original result. Actor, record and time recoverable. |
| R31 | Cross-cutting | Mobility | C | P0 | At 360px operator can capture evidence and retry after failure without duplicate completion. |
| R32 | Cross-cutting | Reconciliation | B | P0 | Every signed job creates exactly one charge source, and farmer balances sum to village totals on the same scope. |
| R33 | Cross-cutting | Live channel | A | P0 | Send real Hindi text to a consented sandbox device. Failed delivery remains visible and retryable. |
| R34 | Cross-cutting | Test checkout | B | P0 | Use Razorpay test order and verify capture before posting a simulated receipt exactly once. Reject live keys. |
| R35 | Cross-cutting | Alternatives | A | P2 | On conflict offer next free slot, then recheck when selected. |
| R36 | Cross-cutting | Insight | B | P2 | Explain negative machine contribution by drilling into source rows. |
| R37 | Cross-cutting | Extras | C | P3 | Offline photo sync deferred until conflict and privacy rules exist. |

## Users and quality targets

Dispatcher captures requests, books and communicates. Operator records own visits and cash. Counter staff use dispatcher permissions. Mechanic handles faults and stock. Owner reviews money and availability. Farmer signs in person without an account. Sarpanch coordinates families without privileged queue access. No public phone directory. Staff see full queue, farmers can see their own position through a staff-shown receipt. Public visibility beyond this needs confirmation.

Inferred targets for a local demo are an interactive board within 2 seconds on 1,200 seeded contacts, no silent losses on retry, legible Hindi, usable phone forms, durable records after restart and a rehearsed reset in under five minutes. Measure on the presentation machine. No SLA or official scoring rubric supplied. Likely priorities in order are integrated coverage, correctness under pressure, usability and credible owner decisions.

## Decisions to confirm with organisers

Team clarification overrides optional integration assumptions. Odoo is optional, live messages and Razorpay test checkout are required. Manual intake cannot guarantee capture before entry. Confirm local conversion, group terms, downtime and pay treatment, travel buffers, tool day rules, reaper equipment and pricing, and season boundaries before using real records. The named subsidy and zero tax are scenario inputs only. The stubble policy motivates follow-up, with no compliance adjudication. Competitor prices, rainfall feeds and automatic price matching are context. See [domain assumptions](domain-model.md) for working defaults.

## Operator acceptance extension · proposed

R10–11 and R31 already require handheld execution. R23 adds field cash. Treat installation as a delivery convenience. Count retyped measurements at desk (target zero), charges after a dropped response and retry (one), and seconds from acknowledged finish to visible bill after manual refresh (target ≤5 on rehearsal network). Require one actual phone, 360 CSS px layout, readable Hindi, file picker, cookies, JS, HTTPS and connectivity for submission. No requirement for a store binary or offline authority appears in the available scope. [Screen tests](mobile-screen-inventory.md) refine these rows. Retained P1 requirements describe backlog acceptance, with commitment governed by [scope](scope.md).
