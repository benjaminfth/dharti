# Operator contract examples · approval baseline

A publishes these examples, B supplies Work, quote and Cash values. [OpenAPI](openapi.yaml) controls HTTP. These planning examples are sufficient to start C01 after approval without Django, a running API, device credentials or a database. Copy literal cases into isolated mobile tests only. Render a labelled mock preview and select states manually. Never calculate balances or infer eligibility from mocked inputs. No mock switch in deployed code.

## HTML contract

A configures template discovery under mobile/templates and static discovery under mobile/static. A selects mobile/login.html for GET and POST /login/?client=operator, including invalid login. The optional query changes presentation only. Send existing form body and CSRF header. Invalid credentials return 200 HTML with generic error. On valid login follow 302 to authorised landing. The server chooses role and scope. Operator logout returns to login. A supplies the 401 handler for mobile/expired.html for anonymous Work or Cash navigation with 401 and a link to the operator login. Command failures remain JSON.

For authenticated operator GETs, B provides the contexts below. All fields shown are required, active may be null. IDs, versions and page are positive integers. day is IST date. Decimal strings, offset times and money follow the route guide. has_next is boolean. Each authenticated page includes the framework CSRF token, escaped display_name (example Arjun) and demo_mode boolean (true for demo) in addition to the examples. A configures shared context. Use a placeholder token only in isolated preview. Login context contains CSRF and invalid_login boolean, initially false. C owns all rendering, event handlers and navigation. Staff desktop templates remain in A/B paths.

GET /work/?day=2027-06-12&page=1 → mobile/work.html

```json
{"day":"2027-06-12","page":1,"has_next":false,"active":null,"assignments":[{"request":41,"version":3,"machine":"T01","village":"Simrol","service":"rotavator","start":"2027-06-12T06:00:00+05:30","meter":"100","rate":"1000.00","unit":"hour"}]}
```

After start replace assignments with [] and active with the following object. For empty Work use [] and null. Use a controllable clock or move the fixture slot to rehearsal time.

```json
{"job":7,"request":41,"machine":"T01","village":"Simrol","service":"rotavator","initial":"100","rate":"1000.00","unit":"hour"}
```

GET /collections/?page=1 → mobile/cash.html

```json
{"page":1,"has_next":false,"lines":[{"charge":18,"job":7,"amount":"3000.00","due":"3000.00"}]}
```

On refreshed Cash substitute due "2000.00" after operator cash, "1500.00" after verified desktop test capture. Use [] for no open lines. No other operators, contact details or checkout options.

## Command examples

All POSTs require current CSRF. Give each mutation a fresh Idempotency-Key UUID, for example 2b832a80-124a-4cbe-bd26-6e7f40153be9 for start only. Exact retry reuses it. Quote has no key. Do not assume consecutive IDs.

| Request | Body | 200 response |
|---|---|---|
| POST /requests/41/start/ | `{"version":3,"initial":"100"}` | `{"id":7,"status":"running","event":93}` |
| POST /jobs/7/quote/ | `{"final":"104","idle":"1","acres":"3"}` | `{"job":7,"quantity":"3.000000","unit":"hour","rate":"1000.00","amount":"3000.00"}` |
| POST /jobs/7/finish/ | Multipart final=104, idle=1, acres=3, assent=true, photo=synthetic JPEG binary | `{"id":7,"status":"signed","event":94}` |
| POST /charges/18/pay/ | `{"amount":"1000.00","method":"cash"}` | `{"id":27,"status":"paid","event":95}` |

Ack.id denotes job for start and finish, receipt for pay. A paid receipt can leave a balance. Always reload server state. Simulate a dropped response by withholding Ack, then supply identical Ack on same-key retry. For expired, forbidden, hidden and unsupported file cases use the same Error shape with 401 session_expired, 403 forbidden, 404 hidden, 413 oversized or 415 invalid_image. Test extra cases below.

```json
[{"code":"stale_version","message":"Refresh Work","fields":{}},{"code":"invalid_measurement","message":"Check reading","fields":{"final":"Must exceed initial"}},{"code":"overpayment","message":"Refresh Cash","fields":{"amount":"Above outstanding"}}]
```

Expect 409, 422 and 422 respectively. At each live gate A/B check server outputs against this pack. C checks actual pages and exchanges without fixtures, including invalid login and wrong-operator access. A records contract changes before any dependent edits.
