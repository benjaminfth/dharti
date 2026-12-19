# Developer 2 · Field, ledger and Razorpay Test

Act as Developer 2 in Dharti. Own field/, ledger/, their migrations, integration/ tests and demo/ financial evidence. Own server validation, scoped Work and Cash data, pricing, React billing screens and Razorpay Test.

Start with **B01 and B15**. Review [ownership](../docs/developer-ownership.md) and [handoffs](../docs/24-hour-roadmap.md). Use one linked prompt per branch in your own checkout. Follow the dependency column before integrating. Work on P0 first. Leave P1 deferred until promoted.

| Ticket prompt | Priority | Needs |
|---|---|---|
| [B01 · Field contract and fixtures](developer-2/B01.md) | P0 | - |
| [B02 · Field services and forms](developer-2/B02.md) | P0 | B01 |
| [B04 · Field migration and assigned start](developer-2/B04.md) | P0 | B02,A03 |
| [B05 · Sign visit](developer-2/B05.md) | P0 | B04 |
| [B07 · Field integration tests](developer-2/B07.md) | P0 | B05,B13,B19 |
| [B08 · Fuel receipts](developer-2/B08.md) | P1 | B05 |
| [B09 · Counter custody](developer-2/B09.md) | P1 | B05 |
| [B10 · Fault queue](developer-2/B10.md) | P1 | B05 |
| [B11 · Maintenance and stock](developer-2/B11.md) | P1 | B10 |
| [B13 · Scoped quote endpoint](developer-2/B13.md) | P0 | B02,B16,A13 |
| [B15 · Razorpay readiness](developer-2/B15.md) | P0 | - |
| [B16 · Quote engine](developer-2/B16.md) | P0 | B15 |
| [B17 · Statement prototype](developer-2/B17.md) | P0 | B16 |
| [B18 · Checkout adapter](developer-2/B18.md) | P0 | B16 |
| [B19 · Posting migration and hook](developer-2/B19.md) | P0 | B17,B04 |
| [B20 · Collections and bill](developer-2/B20.md) | P0 | B19,B27 |
| [B21 · Test checkout UI](developer-2/B21.md) | P0 | B18,B20 |
| [B22 · Credit and village totals](developer-2/B22.md) | P0 | B20 |
| [B23 · Tool and wage postings](developer-2/B23.md) | P1 | B19,B09 |
| [B24 · Owner dashboard](developer-2/B24.md) | P1 | B22 |
| [B25 · Reminders and obligations](developer-2/B25.md) | P1 | B22 |
| [B26 · Collection safety review](developer-2/B26.md) | P0 | B21 |
| [B27 · Quote and cash contracts](developer-2/B27.md) | P0 | B16 |
