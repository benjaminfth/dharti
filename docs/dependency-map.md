# Contract handoffs

[Module dependencies](diagrams/backend-modules.svg) · [Ownership](developer-ownership.md)

A’s shared flows call desk, field and ledger services. B’s ledger reads field facts and desk contacts. Field reads desk assignments. Desk takes availability flags from flows. Never import ledger from field or put cross-app mutations in templates. C consumes rendered contexts and same-origin responses only.

| Deadline | Producer → consumer | Observable handoff | Before availability |
|---|---|---|---|
| Approval / H0 | A+B → C | [OpenAPI](openapi.yaml) and [proposed fixtures](mobile-contract-fixtures.md) available now | C builds isolated previews from literal values |
| H1 | A+B → C | Freeze template names, contexts, roles, errors, Ack IDs and FK names | Record deviations with A before changing consumers |
| H3 | A → B,C | Session login, CSRF, root template discovery and protected Work shell with empty list until H5 | C tests invalid and expired states locally |
| H4 | A → B | Desk migration, gate and fixture 41 | B drafts field models and validations from schema |
| H5 | B → C | Scoped Work HTML context from reserved seed | C swaps preview data for rendered context |
| H6 | A+B → C | Authenticated desk reservation on fresh fixture and assigned start | C continues camera and review against fixtures |
| H7.5 | B via A flow → C | Quote returns ₹3,000, no audit mutation | Use literal quote example |
| H9 | B+A → C | Finish, rollback and real bill | C tests lost-response states locally |
| H11 | B → C | Collections and pay, refresh due on both clients | C rehearses Cash preview |
| H14 | A+B → C | Authorised provider outcomes and updated dues | Isolate provider failure from device QA |

Critical chain runs through session → desk FK → assigned start → quote → signed charge → scoped cash → verified desk capture → village reconciliation. A handles messaging independently. Each producer tests its contract without mobile templates using context assertions and test-only render substitutes. C can work immediately after approval. Live sign-off depends on real services. On drift, owner fixes producer against frozen example or A publishes agreed compatible change first. Never silently adapt mocks to a broken producer.
