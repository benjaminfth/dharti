# 24 hours from approval

The [dependency map](dependency-map.md) defines producer gates. The first live exchange is deliberately smaller than a signed bill. Budget by [owner](developer-ownership.md). Stagger breaks around focused work. Merge tested partials early.

| Hours | Developer 1 · A | Developer 2 · B | Developer 3 · C | Joint exit |
|---|---|---|---|---|
| 0–1 | A01 contract and access | B01 shapes and test keys | C01 mock Work | H1 freeze contracts and show first mock |
| 1–3 | A02 runtime and auth | B02 validators and model draft | C02 navigation and session integration | H3 first authenticated request, protected shell |
| 3–4 | A03 desk migration | B03 prepare Work query | C03 day cards | H4 seed and FK ready |
| 4–6 | A04 reserve and begin | Finish B03 by H5, start B04 | Finish C03, start C04 against mock, verify real start | H5 assigned read, H6 real desk command → phone start → desk refresh |
| 6–7.5 | A05 flow then A06 | Finish B04, start B05 | Continue C04 picker and quote | H7.5 preview from ledger |
| 7.5–9 | Finish A06, start A07 | Finish B05 and render bill | Finish C04, C05 sign | H9 signed job and web charge, no client mocks |
| 9–11 | Finish A07, start A08 | B06 Cash and print | C06 Cash and refresh, begin C07 | H11 both show ₹2,000 |
| 11–14 | Finish A08 and A09 | B07 checkout, start B08 | C07–08 failures, device QA and C09 candidate | H14 authorised delivery and verified test capture, mobile feature freeze |
| 14–15 | Start A10 | Finish B08 and start B09 | Reconcile phone with desk | H15 core review including ₹1,500 due |
| 15–17 | Finish A10, reviews and rest | Finish B09, reviews and rest | Mobile regression and rest | H17 web and server freeze |
| 17–18 | Verify host and backup | Fresh seed and ledger smoke | Build and inspect final PWA files | H18 pin green revision |
| 18–20 | Deploy and check restore | Verify printed totals and provider states | Distribute URL, install, verify device fallback | H20 combined release lock |
| 20–22 | Dispatch | Owner and accounting | Operator and mobile failover | H22 two rehearsals complete |
| 22–24 | Blockers and submission | Reconciliation standby | Device standby | Contingency |

A checks for an existing trusted HTTPS route at H1 for H6 device use. H3 may use loopback pending HTTPS. Without trusted access at H6, C records an emulated result only and reruns on device at H9 or as soon as reachable. H6 may use an authenticated desk test client before board UI lands. Confirm again on actual desk UI by H15. If any gate slips, isolate the failing producer, continue independent work per [handoffs](dependency-map.md), apply [cuts](scope.md) and retest. After freezes allow only release blockers and rerun affected checks. Keep mocks out of release.

[Editable timeline](diagrams/execution-timeline.svg)

```mermaid
gantt
  title Dharti elapsed hours from illustrative midnight
  dateFormat YYYY-MM-DD HH:mm
  axisFormat %H:%M
  section Gates
  Contracts and mock :crit, a, 2027-01-01 00:00, 1h
  Login :crit, b, after a, 2h
  Reservation and start :crit, c, after b, 3h
  Signed bill :crit, d, after c, 3h
  section Delivery
  A Desk and host :e, after c, 11h
  B Ledger and checkout :f, after c, 11h
  C Phone and device QA :g, after c, 8h
  Mobile freeze :milestone, h, after g, 0h
  Server freeze :milestone, i, after f, 0h
  section Release
  Build and deploy :j, after f, 3h
  Rehearse :k, after j, 2h
  Buffer :l, after k, 2h
```
