# One contract across two layouts

[OpenAPI](openapi.yaml) defines wire shapes. [Route matrix](api-contracts.md) maps every operation to a role. Review of v1.0 covers 42 paths and 43 operations. Proposed v1.1 adds quote and an optional presentation query on login. See [contexts and mock exchanges](mobile-contract-fixtures.md). Existing paths, payloads and response shapes stay compatible. Freeze after owner agreement.

| Existing set | Disposition |
|---|---|
| Login GET/POST with client=operator and logout | The query selects the phone layout. Desktop omits it. Use CSRF header on form POST, follow success redirect and navigate to returned same-origin URL. Redisplay generic form on 200 invalid login |
| Health | Ops only |
| Work, start, finish | Reuse scoped HTML and commands. Include version and IDs in rendered controls. Never render photo bytes in lists |
| Collections, pay | Reuse filtered HTML and command. Scope through charge.job.operator before pagination. Operator cash only |
| Fuel and fault | Backlog. Existing role and running-job constraints still apply |
| Other desk, message, fleet, tool, bill, checkout, terms, reminder, wage, commitment and owner operations | Desktop surfaces only. Enforce existing role matrix regardless of user agent |

Use page size 25 with stable ID order, day filter on Work and separate pinned active summary. Join assignments and machine labels, defer binary columns and aggregate only scoped receipts. Inspect SQL count on pages 1 and 2 for N+1. Keep registry search and village filtering at desk. No general search, sync cursor, token refresh, push registration, second backend or upload staging.

## Preview before signing · B route and pricing, A flow, C presentation

POST /jobs/{id}/quote/ accepts JSON e.g. `{"final":"104","idle":"1","acres":"3"}` for job 7 starting at 100. Session plus CSRF. Read-only without replay header, mutation, event or lock reservation. B validates the same measurements as finish, A passes typed inputs and stored terms to B’s pure Decimal function. Reject zero productive time, nonpositive acres and overflow beyond schema. Return 200 WorkQuote with quantity 3, unit hour, rate 1000.00 and amount 3000.00 as strings for numeric decimals. Test area pricing too. Return standard Error on 400 malformed, 401 expired, 403 wrong role or CSRF, 404 hidden or missing, 409 already_closed, 422 invalid_measurement or 500 generic. Never expose another assignment.

Freeze proposed inputs while displaying the quote. Discard responses for superseded inputs. Any change invalidates preview and assent. Submit unchanged quantities, affirmative assent and original file via existing multipart command. Leave boundary to browser. Gate rechecks running ownership, immutable booking rate and initial reading, recomputes, signs and posts once. No client amount accepted. Quote is a UI safeguard. Original finish cannot prove a human viewed the preview. Stronger nonrepudiation would need a different contract.

## Security and transport

Use [Django DB sessions](https://docs.djangoproject.com/en/5.2/topics/http/sessions/) with a proposed two-hour absolute lifetime per login, no silent renewal. Rotate on login, flush on POST logout. Recheck active user, role and object every request and under gate on writes. Disable lost-phone account and purge demo sessions via authorised maintenance before reactivation. Use [masked CSRF token](https://docs.djangoproject.com/en/5.2/howto/csrf/) from current DOM after login. Same-origin fetch only, HTTPS and cookie settings per [architecture](architecture.md). No bearer secrets or provider keys on phone. Use private no-store responses for auth, data and errors, hide sensitive views on pagehide and revalidate on history restoration. Revoke preview URLs and clear file inputs on exit. No localStorage, IndexedDB, worker or saved drafts. Camera apps may retain originals. Use synthetic photos only. Production requires selective revocation, evidence retention controls and lost-device procedures.

## Connectivity and failure matrix

All reads require a server. Keep only the current unsaved form in memory, marked stale on connection loss. Never queue reservations, stock, signatures or payments. Connectivity events are hints. Reconnect enables a deliberate state check, never automatic delivery.

| Observation | C’s mobile client action |
|---|---|
| Submitting | Disable controls, show progress. Generate one UUID per mutation intent, keep payload and key together |
| 200 Ack | Show reference and refresh scoped page. Preview alone never completes work |
| Timeout, disconnect or ambiguous 5xx | Mark outcome unknown. Offer exact same-body/key retry in live tab. Replay scoped by actor and canonical digest including original file hash, before already-closed checks. Changed digest conflicts |
| Reload, killed tab or lost key | Compare server work and receipts with desk by job and event before any new intent. Freeze uncertain cash for manual reconciliation. No guarantee across new keys |
| 401 or 403 | Clear private UI. Sign in again or report denial, refresh assignment and reconcile, never auto-submit |
| 404 or 409 | Stop, explain unavailable or stale state, refresh and consult dispatcher |
| 400, 413, 415 or 422 | Show linked errors. Retain safe fields in tab, replace rejected file or correct values, requote and use new key for changed intent |

[Recovery diagram](diagrams/recovery.svg) shows the online retry path.
