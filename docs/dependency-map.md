# Dependencies and contract freeze

```mermaid
flowchart TD
  Routes[Web and PWA views] --> Flow[Shared flows]
  Flow --> A[Desk services]
  Flow --> B[Field services]
  Flow --> C[Ledger services]
  C -->|Read facts| B
  C -->|Read contacts| A
  B -->|Read assignments| A
  Flow --> Gate[Shared atomic command]
```

Edges indicate imports. A never imports B for availability. Flow passes B flags into A scheduling. B passes signed facts through flow to C. C requests reminders through flow, with A writing notices. Keep flows as thin functions, no second copy of domain rules. A owns orchestration and delegates stub replacement through ticket handoffs.

| By | Producer → consumer | Substitute before merge | Contract check |
|---|---|---|---|
| H1 | A → all | Frozen schema and JSON examples | Confirm field names and enums |
| H2 | B → A,C | availability returns empty flags, job fixture 100→104 with 1 idle | Down flag blocks assignment, quote ₹3,000 |
| H2 | C → A,B | Fake quote and post IDs in tests | Same signed input, same charge |
| H3 | A+B → C | Protected Work shell only | Authenticated GET, no field query before B04 |
| H3.5 | A → B,C | Fixture request 41 with assigned operator and rate | Real auth and FK migrations load |
| H6 | All | Remove happy-path fakes | Reserve → finish → bill from DB |
| H10 | A,C → all | Provider fixtures only in tests | Phone receives Hindi, test payment reconciles |
| H12 | B → A,C | No feature stubs in demo | Compare job, cash and village due across profiles |

Critical chain is shared schema → booking → signed field evidence → charge → verified payment → village balance. Messaging branches immediately after reserve. Setup of both providers, mobile form design and pure pricing tests start concurrently. Never show a stub as working.

H2 B publishes helper interface and C supplies WorkQuote example. A13 connects B validation to C02 pricing by H4. B04 must merge by H4.5 for C05. H6 is blocked by any missing session, assigned job, preview or posting. Use a browser tab if installation is unavailable.
