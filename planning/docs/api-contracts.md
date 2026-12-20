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

Farmer POST `/farmer/bookings/{id}/cancel/` requires session authentication, CSRF, current `version`, replay `token`, and optional `reason` (255 characters maximum). The shared write gate serializes this operation with dispatch booking commands. Ownership is scoped from the authenticated farmer. A request is eligible only in lead, queued or held state with no unreleased slot, job, charge or credit. Success redirects to the owned detail page, sets status to cancelled, retains cancellation metadata, and creates one normal audit Event. Replaying the identical token returns the recorded acknowledgement; a new cancellation attempt against an already-cancelled request receives 409. This HTML workflow does not make provider calls.

Farmer GET `/farmer/profile/` renders profile information, query-derived account metrics, English/Hindi preference, security details and that farmer's support requests. POST has two explicit actions: `save_profile` accepts only `version`, `name`, and `address`; `save_language` accepts only `version` and `language` (`en` or `hi`). Both use session authentication, CSRF, UUID replay protection, current record version, owner scoping, the shared gate and an audit Event. Phone, village, farmer ID, account status and financial data cannot be changed by this form. `GET /farmer/issues/{id}/` shows one support ticket only if it belongs to the signed-in farmer. Its supported status is derived from `resolved`: pending staff review or resolved.

| A | GET `/farmer/bills/` | F | `q:s? status:s? from:date? to:date? sort:s? page:int?` | Current farmer's invoice register and individual receipts; filters do not change ledger data |
| A | GET `/farmer/bills/{id}/` | F | `-` | Current farmer's stored invoice snapshot and payment history |
| A | GET `/farmer/bills/{id}/pdf/` | F | `-` | PDF invoice attachment, scoped to the invoice owner |
| A | GET `/farmer/receipts/{id}/` | F | `-` | One payment's receipt, scoped through the farmer's invoice |
| A | GET `/farmer/receipts/{id}/pdf/` | F | `-` | PDF receipt for one payment |
| A | GET `/farmer/statement/` | F | `from:date? to:date?` | Farmer statement with opening, running and closing balances |
| A | GET `/farmer/statement/pdf/` | F | `from:date? to:date?` | Download the same scoped statement as PDF |

Farmer finance pages are read-only projections of `ledger.Charge`, `ledger.Receipt` and `ledger.Credit`, scoped through the signed-in farmer's request. `GET /farmer/bills/` lists invoice-like charges with search, status, date and sort filters. `GET /farmer/bills/{id}/` shows the stored charge snapshot and all separate receipts. Invoice PDF is `/farmer/bills/{id}/pdf/`. Receipt HTML/PDF are `/farmer/receipts/{id}/` and `/farmer/receipts/{id}/pdf/`. `/farmer/statement/` and `/farmer/statement/pdf/` accept optional ISO `from` and `to` dates and calculate opening, running and closing balances from the same scoped charge and receipt records. These views never create or change ledger entries. Charges do not store tax or discount fields, so documents show those as zero and use the stored charge amount as the invoice total. Business address and logo are not configured on this branch; the business name/contact and Dharti wordmark are used. PDF text currently replaces characters outside the built-in ReportLab font encoding.

Master setup (verified villages, resource tags, service intervals, staff and season configuration) uses controlled seed/config in the sprint. No public master CRUD. See [domain rules](domain-model.md) for transitions and [UI](ui-ux.md) for page contents.

## A01 handoff

Developer A confirmed B and C agreement through the project owner. The [OpenAPI schemas](openapi.yaml) define the first desktop projections. Run `python planning/docs/check_contract.py` with openapi-spec-validator and openapi-schema-validator in a local development environment. Examples illustrate successive stages of the same scenario. Dates in the seed move relative to its reference day.

- A owns the React and TypeScript entry under `frontend/src/`, Vite configuration and the single frontend lockfile. Build into `static/shared/dist/` with a manifest before collectstatic. Django serves the shell and assets from the same origin. B supplies billing screens and C supplies message controls. Send masked CSRF tokens and session cookies on same-origin writes. Never compute prices in React.
- The D, O, F and M group names map to /board/, /owner/, /work/ and /fleet/. Treat a missing or ambiguous operational role as forbidden. Recheck the named account under the gate. Scope before lookup and pagination. Unknown or hidden objects return 404. Changed retries return 409 duplicate_reference. Stale request versions return 409 stale_version.
- Use the [desk field names](database-schema.md) verbatim. B references desk.Request, desk.Resource, desk.Farmer and desk.Village via protected foreign keys. Resource.operator and Event.actor use the built-in auth user. Use Slot.request and Slot.resource for assignment. Machine.resource belongs to B. Depend on the completed A03 desk migration before creating field tables.
- B provides Work items as in the Work example, scoped to the assigned operator. Request 41 at version 2 reserves resources 1, 12 and 26. The operator sees version 3 and meter 100 after reservation. A different operator gets an empty list and a hidden object response on lookup. C renders day, page, has_more, items and optional active job separately. Cash uses Collections items keyed by charge ID with job and due. Preserve the HTML journeys, multipart upload and quote POST.
- A07 provides C with read_notice(actor, notice_id), claim_notice(actor, token, notice_id) and record_result(actor, token, notice_id, state, sid). D/O only. Read returns a scoped notice snapshot. Claim checks eligibility under the gate and returns a fresh dispatch payload only to the winning caller. Replay returns the acknowledgement alone. Suppress stale notices. C calls the provider only after commit and uses a distinct token for the result. A timeout becomes uncertain. Refresh by stored SID only. Never expose the full recipient or provider credentials in the browser.

## Integrated operator and messaging routes
Use the existing start, quote, finish and fuel POSTs. Fill.created_at is the server refill timestamp.
The signed job and one-to-one charge commit together. GET /bills/ and /jobs/{id}/proof/
scope F to their signed visits and allow D/O to review all signed jobs.
GET /inbox/ and /inbox/{id}/audio/ require D/O. POST /inbox/{id}/reply/ requires
CSRF and multipart fields token (UUID) and either body or voice. The event identifies the recipient.
A reservation confirms approval. Cancelling an unreserved linked request rejects it.
Both actions persist one versioned notice before dispatch.

Farmer portal routes and account workflows are documented in [Farmer self-service](farmer-portal.md) and [OpenAPI](openapi.yaml).

## Farmer portal records
Farmer HTML reads remain session scoped. GET `/farmer/bookings/` returns one row per own request; GET `/farmer/bookings/{id}/` returns own request detail. GET and POST `/farmer/bookings/{id}/update/` allow the owner to revise service, field/tool, crop, requested window, duration and note only while the request is `lead`, `queued` or `held` and has no slot or job; POST requires the current positive version and saves through `execute` under the gate. It redirects to the detail page. POST `/farmer/bookings/{id}/issue/` creates a scoped, auditable change or cancellation request; it does not directly cancel a reservation. New field, booking and payment actions retain their existing validation. Field, job and bill detail reads scope before lookup. Lists are stable, scoped and show one record per row with linked detail. Desktop uses a fixed right navigation rail; mobile uses a collapsible top menu and horizontally scrollable registers.
