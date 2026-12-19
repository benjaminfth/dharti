# Booking notices

Developer 1 owns the following integration in desk.notices. Confirm the Python payloads together before enabling delivery. See planning/docs/api-contracts.md and deployment.md.

* Enqueue one immutable booking preview with booking.booking_text using the actual farmer, aware start, service code, Decimal rate and request ID. Dedupe by request, version and kind.
* claim_notice(actor, token, notice_id) scopes to D/O and checks replay, version, current reservation, booking contact, allowlist, consent, opt-out, verified sandbox membership and session window under the gate. Leave ineligible contacts pending. Suppress superseded bookings. Only pending or definitively failed bookings may transition to sending. Commit with audit before returning delivery.Dispatch to the winner only. Otherwise return the durable {id,status,event} acknowledgement or raise shared.errors.Problem. Never issue a payload on replay.
* read_notice(actor, notice_id) returns a scoped mapping with id, state and sid. record_result(actor, token, notice_id, state, sid) rechecks role, scope, claim, SID and transition under the gate. Persist status, SID, safe failure category and audit atomically with replay. Return the acknowledgement. Reject stale refreshes and status regressions. Never release an abandoned sending claim automatically. Review provider evidence privately for uncertain outcomes or failed result commits.
* Configure the four Twilio environment keys in .env.example on the server only. Never redirect another booking to DEMO_PHONE. Separate authorization and private delivery evidence are required for a live handset test. Meta voice webhooks remain independent.

## Messages screen

Developer 1 should confirm list_notices(actor, *, kind, page, sort) in desk.notices. Scope to D/O before lookup. Return the Messages mapping from planning/docs/openapi.yaml, with 25 request-linked notices per page, masked recipient_hint and historical states. Apply optional kind and stable id or -id ordering. Keep phone numbers, secrets, SIDs and raw SDK errors out of preview text. Only expose eligible booking confirmations for sending. Never rely on the browser for enforcement.

Review the initial Vite entry and Django wiring with A14. Keep a single frontend lockfile. The shared desktop can import desk/whatsapp/ui/Messages.tsx with the masked csrf prop and messages.css. Dispatcher and owner access /messages/ from the board. The UI reads /api/messages/ and sends empty command POSTs. Missing A07 services deliberately show an unavailable warning.

## Local verification

Run with the project's configured PostgreSQL test environment, Playwright Core on NODE_PATH, CHROME_PATH pointing to Chrome, and C02_BROWSER and C08_BROWSER set to 1. The browser test shares the disposable monsoon login fixture. Only the notice service and provider are stubbed in the Messages journey.

~~~sh
cd frontend
npm ci --ignore-scripts --no-audit --no-fund
npm run build
cd ..
python -m pip check
python planning/docs/check_contract.py
python manage.py check
python manage.py makemigrations --dry-run --check
python manage.py collectstatic --noinput
python manage.py test mobile.tests.test_c02 shared desk
~~~

Before integration, verify concurrent claims, credential-free replay, stale suppression, audited result persistence, failed commits and status ordering with A07 on PostgreSQL. A browser confirmation or a queued provider response alone does not establish delivery.
