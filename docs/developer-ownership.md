# Exclusive ownership after approval

This matrix supersedes prior assignments. All mobile engineering belongs to Developer 3, including future mobile features. No cross-owner edits to unblock a ticket. Request a change from the owner.

| Lead | Sole write boundary | Accountability and evidence |
|---|---|---|
| [A · Developer 1](../tasks/developer-1.md) | desk/, shared/, config/, manage.py, dependencies, environment examples, templates/, static/shared/, ops/, integration/test_desk.py | Desktop base, intake, board, notices, login server, sessions, CSRF, gate, flows, desk DB, migration coordination, host, TLS, backup and combined release. Prove fair booking, access and authorised delivery |
| [B · Developer 2](../tasks/developer-2.md) | field/, ledger/, integration/test_transactions.py, demo/ | Both app schemas and migrations, backend Work, evidence, quote, collections and payment operations, desktop domain screens, print, fixture values, financial reconciliation. Prove atomic finish and verified receipts |
| [C · Developer 3](../tasks/developer-3.md) | mobile/ including its templates, styles, JS, icons, fixtures, tests and distribution records | Entire PWA architecture and UX, navigation, authentication integration, API consumption, every phone screen and capability, device and cross-client mobile tests, asset build, link distribution, installation and mobile rollback verification |

A edits root instructions, README, OpenAPI and shared planning documents. B specifies field and ledger contracts and supplies expected examples to A. A publishes the agreed [fixture pack](mobile-contract-fixtures.md). C owns mobile architecture, screen inventory, mobile integration and distribution guides. Each owns their prompt, tickets, local instructions and specialist diagrams. A edits shared diagrams. A owns database setup and shared tests configuration. B covers transaction integration. C never writes server, desktop, shared infrastructure or migration files. A and B never implement mobile screens or run mobile QA in C’s place.

## Capacity in person-hours

| Lead | Previous focused core | Revised focused core | Integration and review before H17 | Release through H22 | Active total |
|---|---:|---:|---:|---:|---:|
| A | 11.5 | 14.5 | 1 | 5 | 20.5 |
| B | 10.5 | 15 | 1 | 5 | 21 |
| C | 11.5 | 13 | 2 | 5 | 20 |
| Total | 33.5 | 42.5 | 4 | 15 | 61.5 |

The remaining 10.5 hours across three people include six for final contingency and 4.5 for staggered breaks or slippage. These are aggressive estimates for an experienced team with available hosting and keys. B carries the highest risk from two domains. Keep one bill projection and no dashboard. C spends spare time on mobile regression only. A reviews B’s posting and B reviews A’s gate. C demonstrates phone evidence to reviewers. [Ownership diagram](diagrams/developer-ownership.svg) · [Handoffs](dependency-map.md).
