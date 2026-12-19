# Web and operator PWA · v1.1 proposal

[OpenAPI](openapi.yaml) is the wire contract. Pages GET HTML, export GET CSV, health GET JSON {ok}. Login and logout use CSRF-protected form posts with X-CSRFToken from the page and redirect on success. Invalid login returns generic form. Business mutations use same-origin JSON with session cookie, CSRF header and stable UUID Idempotency-Key. Finish uses multipart. No body for a dash. Mutation success 200 {id,status,event} identifies the affected record and audit event. Refresh the relevant page. No second client-side ledger.

A and B own server routes. C consumes them through the operator PWA. [Operator template contexts and examples](mobile-contract-fixtures.md) complement OpenAPI. D dispatcher, O owner, F field operator, M mechanic, ALL signed in, * public. Letters are alternatives. Apply row scope before lookup. id positive integer, ids distinct list, int signed, n nonnegative minutes, duration positive minutes, s trimmed 1–255, b boolean, phone +91 plus ten digits, q unsigned decimal string up to six places, m INR string two places, d ISO date, t RFC3339 with offset. svc rotavator/drill/combine/reaper/tool. period today/week/season, season key required for season. ? optional. Dates evaluated in Asia/Kolkata. Page lists use page starting 1, 25 rows and id or -id stable sort except business queues always FIFO. Reject unknown input and out-of-range numbers. Use snake_case throughout.

Errors {code,message,fields} with fields mapping names to messages. 400 malformed, 401 no session, 403 role or CSRF, 404 absent or hidden, 409 stale_version/slot_taken/queue_blocked/already_closed/duplicate_reference/insufficient_stock, 422 invalid_measurement/overpayment/missing_factor and other field rules, 413 oversized, 415 invalid image, 500 generic rollback, 503 health. Use custom error handlers including CSRF. Reuse token only on transport retry. Never automatically retry a conflict.

| Lead | Operation | Role | Input | Rule and result |
|---|---|---|---|---|
| A | GET `/login/` | * | `client:operator?` | Login form and CSRF cookie |
| A | POST `/login/` | * | `username:s password:s` plus optional query `client:operator` | Django session login, invalid credentials redisplay generic error |
| A | POST `/logout/` | ALL | `-` | End session |
| A | GET `/health/` | * | `-` | Probe DB and gate existence, no details |
| A | GET `/desk/` | DO | `q:s? state:s? village:id?` | Search leads, farmers, fields and group intake. Include callback backlog |
| A | GET `/board/` | DO | `day:d kind:s?` | Queue and resource day grid in IST including travel, absences and faults |
| A | GET `/messages/` | DO | `kind:s?` | Pending Hindi messages with delivery state and send history |
| A | POST `/leads/` | DO | `phone:phone channel:call,missed,voice,group note:s?` | Capture contact immediately, even without a name |
| A | POST `/farmers/` | DO | `name:s phone:phone village:id` | Create after checking possible duplicates, never infer identity solely from number |
| A | POST `/plots/` | DO | `farmer:id village:id label:s original:q unit:acre,bigha` | Convert once using verified village factor |
| A | POST `/deals/` | DO | `name:s village:id service:svc rate:m` | Create agreed rate for matching group and service |
| A | POST `/requests/{id}/queue/` | DO | `version:id farmer:id plot:id? crop:s? service:svc tool_type:SPR,PMP? desired:t latest:t duration:id travel:n deal:id? rate:m?` | Complete lead or price follow-up. Plot and crop except tools. Manual price only for reaper |
| A | POST `/requests/{id}/hold/` | DO | `version:id hold:b reason:s` | Hold queued or reserved work with reason or release held work to queue |
| A | POST `/requests/{id}/reserve/` | DO | `version:id start:t resources:ids` | Assign or move whole bundle within window, enforce queue and create notice |
| A | POST `/requests/{id}/cancel/` | DO | `version:id reason:s` | Cancel lead, queued, held or reserved only, release slots and notify if promised |
| A | POST `/absence/` | DO | `resource:id start:t end:t` | Block free operator interval only |
| A | POST `/messages/{id}/send/` | DO | `-` | Send pending or definitively failed eligible notice to allowlisted joined phone only |
| A | POST `/messages/{id}/refresh/` | DO | `-` | Fetch provider status by stored SID, no resend |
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

The client query on either login method selects C’s template only. Absence preserves desktop login. Reject unsupported values with 400. Test that choosing operator cannot grant operator privileges. Login success, failure and CSRF rules are unchanged.
