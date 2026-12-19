# Risk register

Estimates are planning judgements. H = high, M = medium, L = low.

| Failure | Probability | Impact | Lead | Prevention and trigger | Fallback |
|---|---|---|---|---|---|
| Overengineering | M | H | A | Reject extra infrastructure at H1 | Revert to synchronous flows |
| Uneven workload | H | H | B | Check burn at H6 and H10 | Others run tests and seed prep for blocked owner |
| Shared-file collision | M | M | A | Single writers, short branches | Owner reapplies minimal diff |
| Incompatible contracts | M | H | A | H1 freeze, golden fixture | Restore last contract and adapt caller |
| Migration conflict | M | H | A | Linear cross-app FK order, fresh install | Forward fix and use matched backup |
| AI-generated inconsistency | H | H | B | Review scopes, states and money code | Revert offending patch, add failing test |
| Bad rate, deposit or idle rule | M | H | B | Hand calculations and negative cases | Block affected posting pending review |
| Scope creep | H | H | C | No P2 before P0 green | Cut in scope order |
| Integration fails | M | H | B | H12 real database journey | All owners fix first broken seam |
| Hosting unavailable | M | H | A | Probe H3, retain laptop | Local release and private DB |
| Time overrun or fatigue | H | H | A | Rotate rest, H19 review | Last green build, disclose omissions |
| Sandbox restrictions | H | H | C | H1 consent and availability check, refresh inbound | Show pending and authorised prior proof |
| Test checkout unavailable | M | H | B | H2 test keys, H16 capture | Separate simulated cash case, disclose gap |
| Uncertain external result | M | H | C | Persist attempt before I/O | Hold and reconcile with provider |
| Photo leakage or fake consent | M | H | B | Private storage, actor checks and visible assent | Disable affected upload, report missing proof |
| Short turnaround after breakdown | M | H | A | Block down asset and preserve rank | Dispatcher reviews waived restart |
| Phone loses POST acknowledgement | H | H | C | Freeze input and retain same key in memory | Reconcile on web before re-entry after reload |
| HEIC, oversize image or permission denial | H | H | C | Exercise actual picker at H1 | Select consented synthetic JPEG, disclose capture gap |
| Untrusted TLS or blocked LAN | M | H | A | Check trust and route by H3 | Loopback two-profile demo, mark handset unverified |
| Stale preview after edit | M | H | C | Invalidate on edit, ignore late response | Requote and repeat assent |
| Shared phone exposes prior session | M | H | A | Logout, no-store and history test | Disable account and revoke sessions |
