# One phone, two sessions, 24 hours

Elapsed hours from approval. The first six hours target one narrow path. Split tickets into draft and merge, keeping a single branch per ticket. [Capacity and review allowances](developer-ownership.md) include staggered breaks. H12 is a target with H12–16 reserved for misses. Do not spend the last eight hours on new features.

| Hours | A · desk | B · field | C · ledger | Joint evidence |
|---|---|---|---|---|
| 0–1 | A01 freeze v1.1, access and consent | B01 device, host and static Work form | C01 keys and test readiness | H1 first phone screen and picker, schema agreed |
| 1–2.5 | A02 session, gate and URLs | B02 models and basic validators 60 min, B03 base and helper 30 | C02 quote engine and example | H2 helper signature and DTO. H2.5 login wired |
| 2.5–3.5 | A03 gate seed first, then fixture 41 | B03 host 30, B06 basic form 30 | C03 statement template | H3 authenticated GET /work/ with protected empty shell, no field query until B04. H3.5 desk migration |
| 3.5–4.5 | A13 and first half A04 | B04 migration and start | C13 preview and cash shape | B04 scoped list and start service by H4.5, merge FK chain |
| 4.5–6 | Finish A04 and A05 | B13 preview 30, B05 finish 60 | C05 posting and C06 bill 30 | H6 desk reservation → phone start, quote and sign → desk bill. Verify both refresh directions |
| 6–8 | A06 and start A07 | Finish B02 negative tests, B06 and begin retry handling | Finish C06 and C04 | H8 live intake and scoped phone cash |
| 8–10 | Finish A07 and start A08 | Finish B13, B07 and start B12 | C07 and start C08 | H10 authorised Hindi delivery and verified test payment |
| 10–12 | Finish A08, A11 | Finish B12, device and negative checks | Finish C08 and C12 | H12 P0 review, account for every omission |
| 12–14 | Fix races and auth | Clear misses, B14 then B08 only if green | Reconcile and run secondary browser | H14 stop stretch work, fall back to last safe flow if red |
| 14–16 | Regression and merge | Phone smoke and restore | Seed and statement checks | H16 web and mobile feature freeze |
| 16–18 | Booking and message failures | Real device QA and release build | Payment failure and totals | H18 pin green SHA and collect static assets |
| 18–20 | Host permissions | Deploy, install and LAN fallback | Reseed isolated demo | H20 final build lock after smoke |
| 20–22 | Dispatch | Operate handset | Owner pitch | H22 two timed rehearsals complete |
| 22–24 | Blockers only | Monitor | Approved submission and pitch | Two-hour contingency, honour earlier submission deadline |

H3 host failure switches to [local drill](mobile-deployment.md). H6 miss stops parallel expansion. Fix the first failing dependency together, then resume core work. Never count fixture-only calls as device proof. Provider unavailability triggers [degraded demo](deployment.md).

[Editable timeline](diagrams/execution-timeline.svg)

```mermaid
gantt
  title Dharti elapsed hours from illustrative midnight
  dateFormat YYYY-MM-DD HH:mm
  axisFormat %H:%M
  section Integration
  Contract and phone form :crit, a, 2027-01-01 00:00, 1h
  Login and scoped GET :crit, b, after a, 2h
  Phone to bill and refresh :crit, c, after b, 3h
  section Desk
  Intake delivery board and guards :d, after c, 6h
  section Field
  Evidence retry and restore :e, after c, 6h
  section Ledger
  Cash checkout and dues :f, after c, 6h
  section Release
  Catch up and regression :g, after f, 4h
  Freeze :milestone, h, after g, 0h
  QA and build :crit, i, after g, 2h
  Deploy and lock :crit, j, after i, 2h
  Rehearse twice :k, after j, 2h
  Buffer :l, after k, 2h
```
