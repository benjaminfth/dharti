# Dharti WhatsApp agent · integration contract for Dev3

The agent lives in desk/whatsapp. The callback owner keeps the existing signed webhook and the DB owner keeps all persistence. The agent consumes committed incoming events inside Django. It has no HTTP route, ORM access or independent queue. The new requirement authorizes Gemini for structured extraction only. Booking eligibility, identity, availability and pricing remain server decisions. Existing ADRs and the shared API document need owner review before activation.

    Meta -> existing webhook -> WhatsAppEvent -> backend worker
      -> store.claim -> raw audio or text -> Gemini -> validation
      -> store.finish under desk gate -> farmer and booking services
      -> session, history, audit and Notice intent in same commit
      -> existing eligible send claim -> cloud.submit -> status reconciliation

## Backend owner

1. Keep one callback. This branch exposes /whatsapp/webhook/. If deployment requires /api/whatsapp/webhook/, mount the same view there, update OpenAPI and configure Meta with the actual HTTPS path. Preserve HMAC on the raw body, app/phone account matching and query redaction. Verify the messages subscription and WABA app subscription. Never forward a client-supplied event to the agent.
2. After committing the inbox, schedule work for text/audio only. Use a durable poller or recoverable queue with per-sender ordering. An on_commit wakeup alone can lose work. Keep the signed POST fast. Preserve original event time and order within batches (current inbox sorts by ID). Route other media to staff. Reconcile status events by account plus outbound wamid, never as chat. Keep monotonic states, error codes and masked logs.
3. Apply STOP and consent checks before Gemini or sending. Cancel queued replies on withdrawal or takeover. Enforce age, account, authorization, verified sender, approved test allowlist and privacy policy. Expose only server-created claims to cloud.submit. Recheck active opt-in and service window at dispatch. Use approved templates outside the window or escalate. Rate-limit, back off on 429 and reconcile unknown outcomes without blind resend. Save Meta ID separately from delivery.
4. Implement the staff endpoints below using existing session auth, CSRF, active staff plus dispatcher/owner object scope, version checks, replay protection and audit. Flutter calls Django only. Keep the agent off until the DB adapter and eligibility checks are ready.

## Database and business service owner

Reuse WhatsAppEvent's (account, message_id, kind) uniqueness. Add or map processing state, lease, attempt count, timestamps, failure code, conversation/session version and inbox-to-outbox links in your own migrations. No second farmer table. Keep a unique session per business account and E.164 sender. Reject ambiguous/shared/unverified matches for human review. No fallback lookup by spoken name, profile, village or model output.

Claim must atomically reserve an incoming wamid, log inbound once, serialize turns by sender, and return a session snapshot. Finish must lock and recheck the lease, session version, opt-outs and takeover, then execute the supplied local transition and persist the result, history, audit and unique reply intent in one transaction. Never hold locks during network I/O. Roll back local failures, recover expired leases, and retry busy events in order. Support staff resolution and audited corrections without changing identity. Limit access and retention of text and audio references.

## Exact backend entry point

Install the updated root requirements. Call the following from trusted worker code **after** the inbox transaction. This is an internal function. Do not publish an agent endpoint or call Gemini in the signed POST.

```python
from desk.whatsapp.processor import process_event

# event is a committed WhatsAppEvent from desk, loaded by the backend
outcome = process_event(event)
```

Use the existing event shape. For a text message, supply account equal to WA_PHONE_ID, message_id equal to the original wamid, kind equal to incoming and payload with from, timestamp (Unix seconds), type equal to text and body. Audio has type equal to audio and id equal to the numeric media ID. Preserve wamid and media ID separately. The sender is the full international number from the signed message, with or without a leading plus. Never guess a local country code. Reject malformed input to a restricted review queue. Ignore status and unsupported media in this worker. Do not treat a missing adapter, invalid event or database outage as successful consumption.

The worker converts the timestamp to Asia/Kolkata before resolving relative dates. A bare weekday means the first occurrence on or after that date. The booking service must recheck time validity and availability at commit. Registration approval and optional acreage skip are explicit text commands. YES, NO, SKIP and HUMAN are supported alongside localized replies in conversation.py. Voice notes carry facts, never authorization to register. New farmers see the registration summary and pending request before confirming. Existing farmers who clearly request a booking go directly to the service once equipment and date are present. General questions receive a limited help prompt.

### ConversationStore handoff

Set WHATSAPP_CONVERSATION_STORE to the import path of your zero-argument class or factory. The interface and DTOs live in [contracts.py](../../desk/whatsapp/contracts.py). The following is pseudocode for owner operations, not a second storage implementation.

```text
claim(incoming)
    dedupe account + message_id and serialize by account + phone_number
    if already completed return "duplicate"
    if leased or older turn pending return "busy" and reschedule
    apply STOP, consent and processing restrictions, return "blocked" if denied
    log inbound once, reserve a recoverable lease with version and record audit
    return Claim(token, Session.model_validate(saved_json)) or Claim(token, Session())

finish(claim, transition)
    lock and verify lease, session version, consent and staff ownership
    if a newer takeover or opt-out won, suppress the stale transition and reply
    decision = transition()  # no network calls
    persist decision.session.model_dump(mode="json")
    persist decision.error and enqueue staff review if present
    if decision.reply is not None, record and enqueue it once for this sender
    complete the claim, commit and return "needs_handoff" on error or "done"
```

Use a long enough lease for two media requests and all configured Gemini attempts, or renew it. If TransitionFailed escapes transition, roll back and propagate that exception unchanged. The processor then calls finish again on the same claim for a safe fallback. Other storage errors must propagate to the worker. On recovery recheck state and replay keys. An existing human_handoff session records inbound traffic with no automatic reply. The first failure has an error code and a fallback text. Flag it to staff even if sending is blocked. Never retry failed bookings outside the desk gate.

Store inbound/outbound history, direction, Meta ID, delivery state and timestamps. Retain the session language, draft and pending request across turns. Define retention and expiry of stale drafts and revalidate identity before reuse. Keep raw audio out of the DB and logs. Scope all staff access and redact request/response bodies, tokens, provider exceptions and temporary media URLs. Log masked numbers via phone.mask_phone only when needed.

### Business services

Choose one integration method. Provide a zero-argument WHATSAPP_BUSINESS_ADAPTER implementing BusinessServiceContract with typed DTOs, or expose the following service names for [DefaultDjangoBusinessAdapter](../../desk/whatsapp/adapters.py). The default passes dictionaries to write functions. Those three Django packages are absent from this branch. If services live under desk, use a custom adapter pointing there. Do not create duplicate apps or tables for these names.

| Default service | Return value and invariants |
| --- | --- |
| farmers.services.find_farmer_by_phone(phone_number) | Unique verified farmer ID as a string, or None only for a truly new sender. Raise ReviewRequired on multiple, revoked or uncertain matches. |
| farmers.services.get_farmer_details(farmer_id) | Dictionary containing farmer_id, name, village and numeric or null field_acres. The service must scope access to the verified binding. |
| fleet.services.get_equipment_choices() | Active code strings. Agent intersects with tractor_rotavator, seed_drill, combine_harvester, straw_reaper, small_tools. |
| farmers.services.register_farmer(data) | Receives phone_number, name, village, field_acres and replay_key. Validate village and acreage, bind the verified sender atomically and return the new ID in reference. |
| bookings.services.create_booking(data) | Receives farmer_id, phone_number, equipment_type, booking_date (ISO), preferred_time, crop_type, additional_notes and replay_key. Recheck ownership, active equipment, machine and operator availability, queue rules and pricing in one atomic reservation. Never treat notes or dates as trusted commands. |

Write results require a strict boolean success. Return {"success": true, "reference": "B42"} only on actual success, {"success": false, "reason": "unavailable"} for a slot conflict, or {"success": false, "reason": "review"} for staff attention. A failure result must leave no partial writes. A success reference must be a nonempty string. Make each replay_key unique per operation and return the original outcome on replay. If desk already queues a booking confirmation, coalesce it with the agent's confirmation to avoid duplicate messages. No availability promise from Gemini is valid.

### Staff API for the backend owner

Use /api/whatsapp/conversations/ as the proposed base. Register these in the shared contract, implement permissions and add API tests on the backend branch. No staff routes were added to Dev3.

| Method and suffix | Behavior |
| --- | --- |
| GET base | Filter by state and is_resolved, paginate scoped results |
| GET <id>/ | Return authorized history, draft, status and version |
| POST <id>/reply/ | Validate message, claim one eligible staff reply, audit outcome |
| POST <id>/takeover/ | Validate enable and reason, set human_handoff or explicitly resume, invalidate in-flight automation |
| POST <id>/resolve/ | Mark resolved and close or reset the draft under the gate |
| PATCH <id>/correction/ | Allowlist farmer and request fields plus notes, revalidate against catalog, reject identity edits and reconfirm changed registration details |

### Runtime and release checks

- Rebuild using the updated requirements and Compose environment. Keep the existing DATABASE_URL, ALLOWED_HOSTS and WA_PHONE_ID, WA_APP_SECRET, WA_VERIFY_TOKEN, WA_ACCESS_TOKEN, WA_GRAPH_VERSION. Do not introduce parallel WHATSAPP_* credentials or a signature bypass. Backend deployment must inject settings into the worker too. Keep PostgreSQL and the installed psycopg driver.
- Set GEMINI_API_KEY and an audio/structured-output capable GEMINI_MODEL available to the account. Use .env.example for limits and retry settings. Never commit .env or expose secrets to clients. Verify permission to send farmer audio to Google before enabling the worker. The downloader accepts HTTPS lookaside.fbsbx.com only and rejects redirects. Confirm Meta's media host and model compatibility with an approved test sender before production. AMR and MP4 acceptance by the model is unverified. A rejected format goes to staff without transcoding or transcription.
- Run python manage.py check, python manage.py makemigrations --check --dry-run, and python manage.py test on isolated PostgreSQL. The tests in this branch use synthetic data, mock Gemini/Meta transport and substitute the missing owner services. They do not establish concurrent reservation safety or live delivery.
- Before release, test duplicate and out-of-order callbacks, worker crash recovery, concurrent same-slot claims, stale takeover, STOP before dispatch, shared numbers, malformed provider results, duplicate notices and delivery failures with the actual owner implementations. Verify unauthorized and wrong-object staff requests fail. Verify a signed OGG/Opus and a text turn in each language with an authorized test handset. Confirm only after backend success.
- To pause automation, stop the agent worker and hold pending automatic sends. Keep authenticated webhook intake and staff triage running. Reconcile leased claims and uncertain outbound outcomes before resuming.

Provider references: [Meta media lookup](https://www.postman.com/meta/whatsapp-business-platform/request/ptjyi84/retrieve-media-url), [Meta download](https://www.postman.com/meta/whatsapp-business-platform/request/zsq66eh/download-media), [Gemini audio](https://ai.google.dev/gemini-api/docs/audio), [Google Gen AI SDK](https://googleapis.github.io/python-genai/).

## Dev3 change inventory and evidence

| Files | Role |
| --- | --- |
| desk/whatsapp/processor.py, conversation.py, responses.py (all under desk/whatsapp) | Worker entry point, multi-turn state and English, Malayalam and Hindi replies |
| desk/whatsapp/contracts.py, adapters.py, phone.py, schemas.py | Owner interfaces, service translation, identity normalization and validation |
| desk/whatsapp/media.py, gemini_service.py | Authenticated media retrieval and direct inline Gemini audio |
| desk/whatsapp/test_agent.py, test_providers.py, tests.py | State, SDK, transport and signed callback tests |
| requirements.txt, .env.example, compose.yaml, .gitignore | Dependencies, server settings and local exclusions |
| planning/docs/whatsapp.md, planning/docs/whatsapp-handoff.md | Integration review and team instructions |

Local verification on Python 3.13 and an isolated PostgreSQL 18.6 instance passed pip check, manage.py check, manage.py makemigrations --dry-run --check and all 27 tests from manage.py test. The callback test posts a signed synthetic message and reads the committed event into process_event explicitly. The agent tests use a fake conversation store and business services. The SDK test intercepts HTTP to inspect the serialized audio bytes. No live provider or staff API was tested. The repository Compose image uses PostgreSQL 16 and was not run. The staticfiles directory was absent during the tests.
