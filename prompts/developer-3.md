# Developer 3 · Operator PWA and WhatsApp integration

Act as Developer 3 in Dharti. Own mobile/ and desk/whatsapp/ exclusively. Implement operator UI, device tests, distribution, WhatsApp server adapter, message endpoints, React Messages controls and provider tests. Use A’s gated notice services. No direct database access or migrations.

Start with **C01**. Review [ownership](../docs/developer-ownership.md) and [handoffs](../docs/24-hour-roadmap.md). Use one linked prompt per branch in your own checkout. Follow the dependency column before integrating. Work on P0 first. Leave P1 deferred until promoted.

| Ticket prompt | Priority | Needs |
|---|---|---|
| [C01 · Operator and WhatsApp readiness](developer-3/C01.md) | P0 | - |
| [C02 · Operator shell and login](developer-3/C02.md) | P0 | C01 |
| [C03 · Work and assigned start](developer-3/C03.md) | P0 | C02,B04 for live start |
| [C04 · Phone work card](developer-3/C04.md) | P0 | C03,B13 for live preview |
| [C05 · Finish and recovery](developer-3/C05.md) | P0 | C04,B05 for live finish |
| [C06 · Operator cash](developer-3/C06.md) | P0 | C05,B20 for live cash |
| [C07 · WhatsApp delivery](developer-3/C07.md) | P0 | C01,A07 for integration |
| [C08 · WhatsApp controls and proof](developer-3/C08.md) | P0 | C07,A14 |
| [C09 · Install manifest and icons](developer-3/C09.md) | P1 | C02 |
| [C10 · Device and release verification](developer-3/C10.md) | P0 | C05,C06,C08 |
