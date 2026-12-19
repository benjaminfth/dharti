# Developer 3 · Exclusive mobile application

Edit mobile/ only, including templates, static assets, mock fixtures, tests and release notes. Follow [ownership](../docs/developer-ownership.md), [delivery gates](../docs/24-hour-roadmap.md) and [verification](../docs/testing-strategy.md). Minutes include focused tests. Handoff times include integration windows. All tickets below are P0 except the optional installation convenience within C09.

| Ticket | Level | Min | Complexity | Needs | Requirements | Deliverable | Acceptance |
|---|---|---|---|---|---|---|---|
| C01 · Mock workspace and screen design | P0 | 60 | M | H0 | R31 | Read fixture pack, map flows and render offline test-only Work preview | H1 360px mock with visible fixture label, no backend |
| C02 · Mobile shell and auth client | P0 | 120 | H | C01 | R29, R31 | Own navigation, login template, logout, CSRF and errors | Invalid credentials and session expiry handled, no stored secrets |
| C03 · Work and start | P0 | 120 | M | C02 | R10, R31 | Render day cards, versioned start, retry key and empty state | H5 scoped live Work, H6 start and stale failure |
| C04 · Capture and review | P0 | 120 | H | C03 | R10, R11 | Picker, preview, quote request, edit invalidation and assent | Reject stale response, require affirmative tap |
| C05 · Finish and refresh | P0 | 60 | H | C04 | R11, R31 | Multipart submit with frozen payload and acknowledgement | At H9 verify job reference against desk |
| C06 · Cash screen | P0 | 90 | H | C05 | R23, R31 | Own lines, simulated cash form, progress and receipt | H11 live ₹1,000 cash, refreshed ₹2,000 due |
| C07 · Recovery and privacy | P0 | 90 | H | C06 | R29, R30, R31 | Lost responses, same-key retry, history and reauthentication | No false success, double tap or restored private view |
| C08 · Device and accessibility tests | P0 | 60 | M | C07 | R31 | Check picker fallback, keyboard, focus, Hindi and narrow layout | Record device evidence and untested platforms |
| C09 · Distribution candidate | P0 | 60 | M | C08 | R31 | Version PWA assets, manifest, icons and launch checklist | No mocks shipped, cold launch or documented browser fallback |

Budget 13 focused hours. Report changed paths, commands, negative tests, evidence and gaps per ticket. A missed live gate stays open even when fixtures pass.
