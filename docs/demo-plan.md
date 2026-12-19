# Four minutes at Dharti

**Pitch.** “One rainstorm fills Dharti’s diary in a morning. We turn each call into a fair booking, each signed field visit into a clear bill, and each payment into a balance the owner can explain.”

A plays dispatcher, B presents accounts and C operates the phone. Use a fresh monsoon seed, dispatcher Meera on laptop, operator Arjun on phone, farmer Ram with joined WhatsApp and owner Kavita in a second browser profile. Set the demo clock or seed the requested interval around actual demo time. Prepare consent before sending. Use a second handset or separate profile for WhatsApp.

| Time | Action and problem | Proof |
|---|---|---|
| 0:00–0:35 | Recover Ram’s missed call. Select his saved 12-bigha field and request rotavator | Illustrative conversion shows three acres without re-entry |
| 0:35–1:10 | Show earlier blocked slot, try a conflicting assignment, then reserve free tractor, attachment and operator. Send Hindi | Conflict reason, buffer and real phone message. Continue while delivery completes |
| 1:10–1:55 | Refresh Work, start, enter 100→104, one stuck hour and three acres. Attach photo, quote and assent | Gross four hours, three charged. Farmer sees ₹3,000 and no extra diesel |
| 1:55–2:45 | Record ₹1,000 simulated cash on phone and ₹500 Razorpay test checkout on desk. Set mandi date | Server-verified test receipt, ₹1,500 due, no live transfer |
| 2:45–3:20 | Owner opens village dues and matches job ID | ₹3,000 billed, ₹1,500 collected, ₹1,500 village debt on isolated seed |
| 3:20–3:50 | Refresh phone Cash and desk bill after replaying the original cash intent in a controlled integration test | One signed job, one charge and two receipts. Time the refresh |
| 3:50–4:00 | Return to farmer statement and phone | Confirm exact amount still owed and message delivery status |

Protect the main narrative. If provider latency exceeds 15 seconds, show pending and return later. Distinguish live, seeded and recorded evidence. For a two-minute slot skip side cases and use prepared payment proof. Differentiators are visible fairness, paying operator time while excluding stuck hours from the bill, and a real Hindi confirmation. Each is tied to an explicit problem. Fairness has high impact and demo value with medium scheduling risk (A08, 90 min after validator). The split meter calculation is high value and low risk (part of B04). Live delivery has high demo value and provider risk (A01+A09, 150 min).

**Technical explanation.** A owns desk and infrastructure, B owns field and money, and C owns the PWA in one Django process. PostgreSQL commits evidence and charges together. A durable notice and a separate test payment attempt protect against external outages.

| Judge question | Suggested answer |
|---|---|
| Could a relative jump the queue? | We check older compatible requests at the proposed slot and display skip reasons. This is a transparent local rule, not globally optimal routing. |
| What if two staff click together? | A database gate serializes writes. We recheck every resource and replay key before commit. Show race evidence only after running it. |
| Does it work for every phone? | The live demo uses a joined WhatsApp sandbox phone. Production needs consent, sender approval and templates. Incoming calls are captured manually. |
| Is contribution profit? | It excludes financing and overhead. We show cash separately from billed work and outstanding debt. |
| Can money be moved? | Only simulated Razorpay receipts are allowed here. Production needs asynchronous reconciliation and recovery. |
| What about a half-finished harvest? | Preserve the interrupted segment and flag it for review. This demo assumes a waived restart and does not apportion partial harvest. |

Measure [R31 targets](requirements.md) during rehearsal and report observed times only. For a standalone phone demonstration start with seeded assigned work, complete it and open Cash against the same server. No desktop operator needed. No offline claim.
