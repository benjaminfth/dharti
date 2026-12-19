# Developer 2 · B ticket prompts

Start with **B01** in a separate checkout. Give your coding agent one linked file at a time from the repository root. Each prompt includes its prerequisites, scope, checks and handoff. Use the [roadmap](../docs/24-hour-roadmap.md) for parallel work and the [task list](../tasks/developer-2.md) for acceptance criteria.

React desktop and Django REST share one origin. A01 and B01 run together to freeze desktop reads and preserve C’s operator PWA. The estimates below predate React and REST setup.

| Prompt | Needs | Original estimate | Handoff |
|---|---|---|---|
| [B01 · Field and ledger contracts](developer-2/B01-contracts.md) | H0 | 60 min | H1 · A01 and C01 |
| [B02 · Field schema and validation](developer-2/B02-field-validation.md) | B01 | 120 min | H3 draft · A03 before migration |
| [B03 · Work and start](developer-2/B03-work-start.md) | B02, A03 for migration | 120 min | H5 Work and H6 start · A03/A04 |
| [B04 · Quote and ledger migration](developer-2/B04-quote.md) | B03 | 90 min | H7.5 · A05 and C |
| [B05 · Finish and posting](developer-2/B05-finish-posting.md) | B04,A05 | 90 min | H9 · A05 and C |
| [B06 · Cash and statements](developer-2/B06-collections-print.md) | B05 | 120 min | H11 · C Cash and desk print |
| [B07 · Test checkout](developer-2/B07-test-checkout.md) | B06 | 150 min | H14 · authorised Test Mode only |
| [B08 · Credit and village totals](developer-2/B08-credit-village.md) | B06 | 60 min | H15 · B09 |
| [B09 · Reconciliation and races](developer-2/B09-reconciliation.md) | B07,B08 | 90 min | H17 freeze · H18–20 financial smoke |
