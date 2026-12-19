# Web and operator PWA · v1.2 baseline

[OpenAPI](openapi.yaml) is the wire contract. Existing page GETs return HTML. React reads JSON at the matching /api/ path with identical filters and permissions. Preserve operator HTML. Export GET CSV, health GET JSON {ok}. Login and logout use CSRF-protected form posts with X-CSRFToken from the page and redirect on success. Invalid login returns generic form. Business mutations use same-origin JSON with session cookie, CSRF header and stable UUID Idempotency-Key. Finish uses multipart. No body for a dash. Mutation success 200 {id,status,event} identifies the affected record and audit event. Refresh the relevant page. No second client-side ledger.

A/B/C own routes. D dispatcher, O owner, F field operator, M mechanic, ALL signed in, * public. Letters are alternatives. Apply row scope before lookup. id positive integer, ids distinct list, int signed, n nonnegative minutes, duration positive minutes, s trimmed 1–255, b boolean, phone +91 plus ten digits, q unsigned decimal string up to six places, m INR string two places, d ISO date, t RFC3339 with offset. svc rotavator/drill/combine/reaper/tool. period today/week/season, season key required for season. ? optional. Dates evaluated in Asia/Kolkata. Page lists use page starting 1, 25 rows and id or -id stable sort except business queues always FIFO. Reject unknown input and out-of-range numbers. Use snake_case throughout.

Errors {code,message,fields} with fields mapping names to messages. 400 malformed, 401 no session, 403 role or CSRF, 404 absent or hidden, 409 stale_version/slot_taken/queue_blocked/already_closed/duplicate_reference/insufficient_stock, 422 invalid_measurement/overpayment/missing_factor and other field rules, 413 oversized, 415 invalid image, 500 generic rollback, 503 health. Use custom error handlers including CSRF. Reuse token only on transport retry. Never automatically retry a conflict.

| Lead | Operation | Role | Input | Rule and result |
|---|---|---|---|---|
| A | GET `/login/` | * | `-` | Login form and CSRF cookie |
| A | POST `/login/` | * | `username:s password:s` | Django session login, invalid credentials redisplay generic error |
| A | POST `/logout/` | ALL | `-` | End session |
| A | GET `/health/` | * | `-` | Probe DB and gate existence, no details |
| A | GET `/desk/` | DO | `q:s? state:s? village:id?` | Search leads, farmers, fields and group intake. Include callback backlog |
| A | GET `/board/` | DO | `day:d kind:s?` | Queue and resource day grid in IST including travel, absences and faults |
| C | GET `/messages/` | DO | `kind:s?` | Pending Hindi messages with delivery state and send history |
| A | POST `/leads/` | DO | `phone:phone channel:call,missed,voice,group note:s?` | Capture contact immediately, even without a name |
| A | POST `/farmers/` | DO | `name:s phone:phone village:id` | Create after checking possible duplicates, never infer identity solely from number |
| A | POST `/plots/` | DO | `farmer:id village:id label:s original:q unit:acre,bigha` | Convert once using verified village factor |
| A | POST `/deals/` | DO | `name:s village:id service:svc rate:m` | Create agreed rate for matching group and service |
| A | POST `/requests/{id}/queue/` | DO | `version:id farmer:id plot:id? crop:s? service:svc tool_type:SPR,PMP? desired:t latest:t duration:id travel:n deal:id? rate:m?` | Complete lead or price follow-up. Plot and crop except tools. Manual price only for reaper |
| A | POST `/requests/{id}/hold/` | DO | `version:id hold:b reason:s` | Hold queued or reserved work with reason or release held work to queue |
| A | POST `/requests/{id}/reserve/` | DO | `version:id start:t resources:ids` | Assign or move whole bundle within window, enforce queue and create notice |
| A | POST `/requests/{id}/cancel/` | DO | `version:id reason:s` | Cancel lead, queued, held or reserved only, release slots and notify if promised |
| A | POST `/absence/` | DO | `resource:id start:t end:t` | Block free operator interval only |
| C | POST `/messages/{id}/send/` | DO | `-` | Send pending or definitively failed eligible notice to allowlisted joined phone only |
| C | POST `/messages/{id}/refresh/` | DO | `-` | Fetch provider status by stored SID, no resend |
| B | GET `/work/` | FDO | `day:d?` | Assigned jobs and active visit, operator restricted to own |
| B | GET `/tools/` | DO | `q:s? overdue:b?` | Custody list with overdue days and borrower |
| B | GET `/fleet/` | MDO | `q:s?` | Mechanic alert queue, service thresholds, parts and availability |
| B | POST `/requests/{id}/start/` | F | `version:id initial:q` | Assigned, reserved, within slot, available machine, current reading or higher |
| B | POST `/jobs/{id}/quote/` | F | `final:q idle:q acres:q` | Read-only JSON preview with CSRF, no replay key. Return WorkQuote per [integration](mobile-integration.md) |
| B | POST `/jobs/{id}/finish/` | F | `final:q idle:q acres:q assent:b photo:file` | Require assent and image, sign once and post charge |
| B | POST `/jobs/{id}/fuel/` | F | `litres:q cost:m` | Only own running job, use job machine |
| B | POST `/requests/{id}/checkout/` | DO | `condition:s due:d deposit:m` | Reserved tool, due within reservation, require 1000.00 |
| B | POST `/loans/{id}/return/` | DO | `condition:s damage:m` | Open only, damage zero to deposit, settle custody and post hire |
| B | POST `/machines/{id}/fault/` | FMDO | `detail:s reading:q? idle:q?` | Running job requires readings. Operator must own current job. Quarantine bundle and alert |
| B | POST `/faults/{id}/repair/` | MO | `-` | Close open fault and release down flag |
| B | POST `/machines/{id}/service/` | MO | `reading:q cost:m` | Idle machine, current reading and configured interval, advance due meter |
| B | POST `/parts/{id}/move/` | MO | `delta:int reason:s service:id?` | Receipt or issue, check available units |
| B | GET `/bills/` | DO | `q:s? village:id?` | Farmer receivables list including credits |
| B | GET `/farmers/{id}/bill/` | DO | `-` | Print consolidated statement with line balances |
| B | GET `/collections/` | FDO | `-` | Own job cash collection for operators, all open lines and reminder queue for desk |
| B | GET `/owner/` | O | `period:period season:s?` | Machine and village figures, wages, instalments and claims |
| B | GET `/export/` | O | `period:period season:s?` | Download same report as CSV |
| B | POST `/charges/{id}/order/` | DO | `amount:m` | Create bounded INR test order. Ack id identifies attempt, reload collections for checkout options |
| B | POST `/attempts/{id}/verify/` | DO | `razorpay_order_id:s razorpay_payment_id:s razorpay_signature:s` | Verify against stored order and fetched captured payment, post simulated receipt once |
| B | POST `/charges/{id}/pay/` | FDO | `amount:m method:cash,upi reference:s?` | Require UPI ref, no excess, operator cash only for own job |
| B | POST `/requests/{id}/terms/` | DO | `due:d note:s?` | Set crop sale date for outstanding work |
| B | POST `/requests/{id}/remind/` | DO | `-` | One outbox item per due unpaid request per IST day |
| B | POST `/wages/{id}/pay/` | O | `-` | Mark unpaid accrual settled once |
| B | POST `/commitments/` | O | `machine:id kind:emi,subsidy basis:m due:d ref:s` | Calculate EMI as entered or 40 percent of eligible basis |
| B | POST `/commitments/{id}/advance/` | O | `state:submitted,received,paid` | EMI due to paid or subsidy draft to submitted to received |

### Example exchange

POST /requests/41/reserve/ with {"version":2,"start":"2027-06-12T06:00:00+05:30","resources":[1,12,26]} → 200 {"id":41,"status":"reserved","event":92}. A competing slot returns 409 {"code":"slot_taken","message":"Refresh availability","fields":{"resources":"T01 busy"}}. IDs illustrative. Do not expose the other borrower's details.

Master setup (verified villages, resource tags, service intervals, staff and season configuration) uses controlled seed/config in the sprint. No public master CRUD. See [domain rules](domain-model.md) for transitions and [UI](ui-ux.md) for page contents.

## A01 handoff

Developer A confirmed B and C agreement through the project owner. The [OpenAPI schemas](openapi.yaml) define the first desktop projections. Run `python planning/docs/check_contract.py` with openapi-spec-validator and openapi-schema-validator in a local development environment. Examples illustrate successive stages of the same scenario. Dates in the seed move relative to its reference day.

- A owns the React and TypeScript entry under `frontend/src/`, Vite configuration and the single frontend lockfile. Build into `static/shared/dist/` with a manifest before collectstatic. Django serves the shell and assets from the same origin. B supplies billing screens and C supplies message controls. Send masked CSRF tokens and session cookies on same-origin writes. Never compute prices in React.
- The D, O, F and M group names map to /board/, /owner/, /work/ and /fleet/. Treat a missing or ambiguous operational role as forbidden. Recheck the named account under the gate. Scope before lookup and pagination. Unknown or hidden objects return 404. Changed retries return 409 duplicate_reference. Stale request versions return 409 stale_version.
- Use the [desk field names](database-schema.md) verbatim. B references desk.Request, desk.Resource, desk.Farmer and desk.Village via protected foreign keys. Resource.operator and Event.actor use the built-in auth user. Use Slot.request and Slot.resource for assignment. Machine.resource belongs to B. Depend on the completed A03 desk migration before creating field tables.
- B provides Work items as in the Work example, scoped to the assigned operator. Request 41 at version 2 reserves resources 1, 12 and 26. The operator sees version 3 and meter 100 after reservation. A different operator gets an empty list and a hidden object response on lookup. C renders day, page, has_more, items and optional active job separately. Cash uses Collections items keyed by charge ID with job and due. Preserve the HTML journeys, multipart upload and quote POST.
- A07 provides C with read_notice(actor, notice_id), claim_notice(actor, token, notice_id) and record_result(actor, token, notice_id, state, sid). D/O only. Read returns a scoped notice snapshot. Claim checks eligibility under the gate and returns a fresh dispatch payload only to the winning caller. Replay returns the acknowledgement alone. Suppress stale notices. C calls the provider only after commit and uses a distinct token for the result. A timeout becomes uncertain. Refresh by stored SID only. Never expose the full recipient or provider credentials in the browser.

## A16-A23 administration

Settings uses the existing same-origin desktop read and command conventions. Owners manage named employees and assign one fixed operational role. Staff cannot change their own access. Technical superusers and Django admin accounts are outside this directory. Adding an operator creates a schedulable resource with their immutable employee code. Disable or reassign only after moving active and future bookings. No destructive deletes.

Dispatchers can read only the operator roster and leave slots in Settings. D/O can book and release leave using resource ID, offset timestamps and the current leave version. Owners control equipment activation, village conversion factors, company display name and contact, and standard rates for future intake. Use empty strings for unavailable phone or factor. Rate strings use two decimal places. Audit pages show newest first, 25 records at a time, without payloads, credentials or contact details.

### Account setup and credentials

Only the owner and employee use the new credential forms. Existing login, session cookies, role landings, Work, mobile and billing contracts stay unchanged. A temporary password is a setup credential valid only at /password/. Pending accounts cannot authenticate at /login/. On the CSRF-protected password form verify the named account's current or temporary credential, then require a different confirmed password. A form UUID identifies the command. A successful change consumes the old credential, invalidates old sessions and redirects to login. A lost response requires signing in with the new password before repeating any change. Owner resets use the same account version and gate as employee edits. Clear existing sessions on access changes.

Developer A confirmed B and C agreement on 2026-12-19. Setup must precede workspace access. Password resets, account disablement and role changes revoke active sessions. D/O/F/M roles and business API permissions stay unchanged.
