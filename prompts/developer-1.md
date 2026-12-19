# Developer 1 · Desk, shared runtime and React foundation

Act as Developer 1 in Dharti. Own desk/, config/, shared/, root dependencies, templates/, static/shared/, ops/, desk migrations, OpenAPI and integration wiring. Reserve desk/whatsapp/ for C. Own booking notices and gated persistence only.

Start with **A01**. Review [ownership](../docs/developer-ownership.md) and [handoffs](../docs/24-hour-roadmap.md). Use one linked prompt per branch in your own checkout. Follow the dependency column before integrating. Work on P0 first. Leave P1 deferred until promoted.

| Ticket prompt | Priority | Needs |
|---|---|---|
| [A01 · Freeze React and REST contracts](developer-1/A01.md) | P0 | - |
| [A02 · Bootstrap shared runtime](developer-1/A02.md) | P0 | A01 |
| [A03 · Desk migrations and seed](developer-1/A03.md) | P0 | A02 |
| [A04 · Bundle validator](developer-1/A04.md) | P0 | A03 |
| [A05 · Wire first full transaction](developer-1/A05.md) | P0 | A04,A07 |
| [A06 · Inbox and queue form](developer-1/A06.md) | P0 | A05,A14 |
| [A07 · Booking outbox and persistence](developer-1/A07.md) | P0 | A03,A04 |
| [A08 · Board and rain moves](developer-1/A08.md) | P0 | A06,A07 |
| [A09 · Deals and holds](developer-1/A09.md) | P1 | A08 |
| [A10 · Recovery and reaper](developer-1/A10.md) | P1 | A08 |
| [A11 · Guard and replay audit](developer-1/A11.md) | P0 | A08 |
| [A12 · Reminder and fault eligibility](developer-1/A12.md) | P1 | A10,B25 |
| [A13 · Session lifecycle and quote wiring](developer-1/A13.md) | P0 | A02,B16 |
| [A14 · React shell and host](developer-1/A14.md) | P0 | A02 |
| [A15 · Deployment recovery](developer-1/A15.md) | P0 | A14,B07 |
