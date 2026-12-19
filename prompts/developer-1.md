# Developer 1 · A ticket prompts

Start with **A01** in a separate checkout. Give your coding agent one linked file at a time from the repository root. Each prompt includes its prerequisites, scope, checks and handoff. Use the [roadmap](../docs/24-hour-roadmap.md) for parallel work and the [task list](../tasks/developer-1.md) for acceptance criteria.

React desktop and Django REST share one origin. A01 and B01 run together to freeze desktop reads and preserve C’s operator PWA. The estimates below predate React and REST setup.

| Prompt | Needs | Original estimate | Handoff |
|---|---|---|---|
| [A01 · Contract and access](developer-1/A01-contracts.md) | H0 | 60 min | H1 · B01 and C01 |
| [A02 · Runtime and authentication](developer-1/A02-runtime-auth.md) | A01 | 120 min | H3 · B and C |
| [A03 · Desk schema and seed](developer-1/A03-desk-schema.md) | A02 | 60 min | H4 · B03 |
| [A04 · Reservation and start flow](developer-1/A04-reservation-start.md) | A03, B03 for live start | 120 min | H6 · B03 and C |
| [A05 · Shared posting flow](developer-1/A05-posting-flow.md) | A04, B04 interface | 60 min | H7.5 preview and H9 posting · B04/B05 |
| [A06 · Desktop base and host](developer-1/A06-desktop-host.md) | A02 | 90 min | H9 · A07 and B’s React screens |
| [A07 · Intake and conversions](developer-1/A07-intake.md) | A03,A06 | 90 min | H11 · A08 |
| [A08 · Board and moves](developer-1/A08-board-moves.md) | A04,A07 | 90 min | H14 board and H15 real UI review |
| [A09 · Hindi confirmation](developer-1/A09-hindi-notices.md) | A04 | 120 min | H14 · authorised delivery |
| [A10 · Integrity and release checks](developer-1/A10-release-integrity.md) | A08,A09 | 60 min | H17 freeze · H18–20 release checks |
