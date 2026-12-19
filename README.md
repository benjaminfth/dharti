# Dharti Agri Rentals · 24-hour build plan

Approved design — Django modular monolith, PostgreSQL, React desktop with same-origin REST, and an online operator PWA. The local build includes staff login, a dispatch dashboard with intake and reservations, owner overview, desk records and a demo seed.

## Field operations and WhatsApp

Use the dispatch board to approve and reserve a request or reject it. The assigned operator signs in at /work/, selects the scheduled day and starts within the work window. Record refills when they happen. The server timestamps each entry. Submit final readings, idle hours, acres and a JPEG or PNG for on-screen farmer review. Confirmation and Finish work post one bill. Job history at /bills/ shows the signed readings, private proof and diesel log. Rotavator billing uses net hours. Drill, combine and reaper use actual acres. The agreed request rate applies.

Compose runs the Meta webhook and inbox in Django. Set WA_PHONE_ID, WA_APP_SECRET, WA_VERIFY_TOKEN, WA_ACCESS_TOKEN and WA_GRAPH_VERSION or use their existing WHATSAPP_* equivalents in .env. Add only verified, consenting test numbers to WA_ALLOWED_PHONES as comma-separated international numbers. DEMO_PHONE is the single-contact fallback. Restart with the build command below.

For live inbound delivery, route public HTTPS /whatsapp/webhook/ to the local web service, add its hostname to ALLOWED_HOSTS alongside localhost and 127.0.0.1, verify the callback in Meta and subscribe to messages. Keep staff pages private. Use HTTPS for phone camera and microphone access, configure CSRF_TRUSTED_ORIGINS and set DJANGO_LOCAL_HTTP=false behind HTTPS.

Open Messages → WhatsApp inbox for text or voice replies. Send only to joined contacts within the conversation window. For older conversations set WA_STATUS_TEMPLATE and WA_TEMPLATE_LANGUAGE to an approved template with one body parameter containing the booking update. Review failed deliveries in Messages before retrying. Never retry ambiguous submissions without checking the provider. Missing credentials leave booking notices pending. Meta status callbacks update the stored delivery state. Staff handle replies directly. No automated AI agent runs.

## Local setup

Start Docker Desktop with Linux containers. From the repository root, run `python ops/init_env.py` once if you have no `.env`. Keep this ignored file paired with the local PostgreSQL volume. Existing installations can go straight to the startup command.

```sh
docker compose up -d --build --wait
```

Open [Staff sign-in](http://127.0.0.1:8000/login/) after the command succeeds. The root URL is unused. The default Compose project name is `dharti-a00` to reuse the original database volume. PostgreSQL stays private and the web port binds to loopback only. This stack uses a local database role with test database creation rights.

1. Compose waits for PostgreSQL to accept connections.
2. The one-time `verify` service validates OpenAPI, checks Django and migration drift, and runs the test suite on a separate PostgreSQL test database.
3. After the tests pass, it applies committed migrations, checks for pending migrations and verifies the write gate. An optional demo seed runs last.
4. Gunicorn starts after verification succeeds. Compose waits for [health](http://127.0.0.1:8000/health/) to report success.

Use `docker compose ps -a` for status. The expected result is healthy db and web containers plus `verify` exited with code 0. See `docker compose logs verify` for test results or `docker compose logs web` for server errors. Use `docker compose stop` to preserve data. Use the startup command again after code changes. A plain restart skips the verification sequence.

For another checkout on this machine set distinct `COMPOSE_PROJECT_NAME` and `DHARTI_PORT` values in its own `.env`, for example `dharti-b` and `8001`. Use that project name with `ops/seed_local.py -p` too.

### Staff administration

For the seeded demo, sign in as `owner` and open [Settings](http://127.0.0.1:8000/settings/). For an unseeded installation with no accounts, run the following command after Compose starts. It prompts privately for a temporary password, creates one business owner under the gate, and refuses to run if any account exists. Choose either initial owner setup or demo seeding on an empty database.

```sh
docker compose exec web python manage.py create_owner
```

1. In **Settings ? Employees**, select **Add employee**. Enter a name, username, unique employee code, role and temporary password. Phone is optional. Field operators join the roster under their employee code. Never reuse a password or share it through the audit log.
2. Give the named employee their credentials privately. At sign-in choose [First sign-in or password reset](http://127.0.0.1:8000/password/). Enter the temporary password, choose a different password of at least 12 characters and sign in with it. The temporary credential cannot open a workspace. Staff can also use this page to change an existing password.
3. Expand an employee to update their contact details, assign one of the four fixed roles, disable access or issue a reset. Resetting credentials, disabling an employee and changing roles clear that employee's active database sessions. Another owner must change your own role or access. Keep a second trusted owner available for recovery. Accounts and employee codes are retained for history.
4. **Leave** is available to dispatchers and owners. Review upcoming duties before booking or releasing an absence. Resolve reservations, ongoing work and future leave before disabling a resource or removing an operator from the roster.
5. **Equipment** manages scheduling codes and activation. Powered equipment still needs field-side meter setup. **Villages** controls verified acres per bigha. Leave the factor blank for acres only. **Business** stores contact details and standard service prices for new queue entries. Existing plots and queued rates retain their snapshots.
6. **Audit log** shows the newest 25 events per page with the named actor, time, action, record and outcome. It excludes request bodies and credentials.

### Local monsoon demo

For a fresh demo with startup seeding, set `DHARTI_SEED_DEMO=true` and a generated disposable `DEMO_PASSWORD` (12 to 255 characters) in the ignored `.env` before startup. Keep them private. Only the verification container receives these settings. The seed refuses unrelated existing data and preserves a previous seed. Disable the flag after the first successful seed if desired.

Alternatively, leave startup seeding off (the default) and run `python ops/seed_local.py` once after startup. This method generates the password in `.env.demo`. Keep the original credentials with the volume. Switching methods or changing the password variable does not rotate existing account passwords.

Use `dispatcher`, `owner`, `mechanic` or `operator01` through `operator10` at /login/. Request 41 is queued for 06:00 IST tomorrow on first seed. For a fixed reference date, use `--day 2027-06-12` on the first run. The seed includes two operator absences. Machine fixtures and financial posting require B’s handoff. No external services are contacted.

See [Reading order](#reading-order) below for deployment steps and each developer's tickets.

### Dispatcher and owner dashboards

Sign in as `dispatcher` to open [Dispatch board](http://127.0.0.1:8000/board/). Choose a day, filter the queue by service or search for a farmer, village or request ID. Select a row for contact details. Expand a resource group to check individual units. The board starts on the current IST day if it has slots or queued work, otherwise the next queued date when available. Requests belong to their requested start date. Callbacks and All requests span all days.

Sign in as `owner` for [Owner overview](http://127.0.0.1:8000/owner/). It shows daily demand and capacity with a link to dispatch. Free means an active resource with no unreleased slot overlapping that day. Expand a group for free intervals. Inactive includes units unavailable through active work or a down flag. Refresh for a new snapshot.

Open **Callbacks** to log a phone number before registering a farmer. Complete a callback by choosing a matching contact or adding one. Use an existing field or add the original area and unit. Bigha requires a verified village factor. Enter the earliest start and latest finish in IST with a duration in minutes. Inbound travel is at least 30 minutes for machine work and zero for tools.

Expand a booking to choose a start and each resource. Reservations appear above the queue on the occupied day. Open a reservation to change the bundle or time within the original window, or cancel with a reason. A feasible older request for the same service and tool subtype takes precedence. Changes queue Hindi notices locally without contacting a provider.

The field app and scoped Work JSON are connected. Operator HTML is still a placeholder. The monsoon seed has no machine readings. Use B's [integration fixture](integration/B07.md) in a separate test database. A finish attempt rolls back until ledger posting is integrated. See [recovery checks](ops/smoke.md#private-recovery-rehearsal).

Compose builds React and TypeScript in a Node stage and serves the resulting assets from Django through WhiteNoise. No separate frontend server is required. For local frontend work outside Docker, use Node 24 and run `npm --prefix frontend ci` then `npm --prefix frontend run build` before Django tests or static collection. Restart Django after rebuilding the manifest. Follow the [design system](DESIGN.md) and [product brief](PRODUCT.md).

The most valuable proof is one farmer’s story. Recover a missed call, reserve scarce resources fairly, show the real phone confirmation, record four meter hours with one stuck hour, and explain a ₹3,000 bill and ₹1,500 remaining balance. Tool and harvest side cases stay in the backlog. The standalone original brief is absent here. Check the six-scene requirements transcription against it before approval.

[Operator architecture](planning/docs/mobile-architecture.md) · [Screens](planning/docs/mobile-screen-inventory.md) · [Shared API and recovery](planning/docs/mobile-integration.md) · [Installation](planning/docs/mobile-deployment.md)

## Developer workspaces

Keep shared plans in [planning/](planning/). Each developer works in a separate checkout on a ticket branch. Follow the [worktree guide](planning/docs/git-strategy.md) and [ownership rules](planning/docs/developer-ownership.md).

- **A** owns the shared runtime, React foundation and `desk/` except WhatsApp.
- **B** owns `field/`, `ledger/` and integration tests.
- **C** owns `mobile/` and `desk/whatsapp/`.

## Reading order

1. [Requirements and acceptance](planning/docs/requirements.md) · [Scope and estimates](planning/docs/scope.md) · [Decisions and alternatives](planning/docs/architecture-decisions.md)
2. [System diagrams and security](planning/docs/architecture.md) · [Domain policy](planning/docs/domain-model.md) · [Database](planning/docs/database-schema.md) · [API guide](planning/docs/api-contracts.md) · [OpenAPI](planning/docs/openapi.yaml)
3. [Page map](planning/docs/ui-ux.md) · [Owners](planning/docs/developer-ownership.md) · [Dependencies](planning/docs/dependency-map.md) · [Roadmap](planning/docs/24-hour-roadmap.md) · [Git and repository](planning/docs/git-strategy.md)
4. [Tests and fixtures](planning/docs/testing-strategy.md) · [Deployment and integrations](planning/docs/deployment.md) · [Risk register](planning/docs/risk-register.md) · [Demo and judge questions](planning/docs/demo-plan.md)

| Developer | Responsibility | Start |
|---|---|---|
| 1 | Desk, shared runtime and React foundation | [Prompts](planning/prompts/developer-1.md) · [Tickets](planning/tasks/developer-1.md) |
| 2 | Field, ledger and Razorpay Test | [Prompts](planning/prompts/developer-2.md) · [Tickets](planning/tasks/developer-2.md) |
| 3 | Operator PWA and WhatsApp integration | [Prompts](planning/prompts/developer-3.md) · [Tickets](planning/tasks/developer-3.md) |

Start A01, B01 and C01 together. B15 covers payment readiness. Confirm contracts before dependent code. Developer 3 owns the WhatsApp integration. Developer 1 persists booking notices atomically. Provider actions and deployment require separate human authorization.

### A10 recovery and reaping

Open **Recovery and reaping** on the dispatch board to find affected requests across dates. Choose an entry to open the original queue row. Review any partial work with the farmer before scheduling a full restart. Reassignment checks the original window, equipment availability, operator leave and queue priority again. An expired window requires manual resolution. Repairing machinery never restores released slots.

- In B10's gated fault command, mark the machine down, close any running job as interrupted and call `desk.booking.disrupt(machine.resource)` before commit. The callback returns affected request IDs. It releases complete bundles, keeps arrival times and queues Hindi change notices. C handles authorised delivery after commit.
- The existing completion callback creates one reaper request per completed combine. The provisional start is 06:00 IST the next day, with a seven-day window, 120 minutes of work and 30 minutes of travel. Confirm the agreed per-acre rate and adjust the provisional times before reserving. Other services generate no child.
- The field fault command remains separate. A failed posting rolls back the child and completion together. Use `python manage.py test desk.tests.test_recovery` with PostgreSQL to exercise the internal hooks independently. No provider call is required.
