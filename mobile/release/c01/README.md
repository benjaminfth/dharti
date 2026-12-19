# C01 · Operator and WhatsApp readiness

Open [work.html](work.html) locally in a browser. This standalone preview uses only synthetic data. It is excluded from the Django and Docker release. The selector changes test scenarios and provides no authentication. There are no network calls, submissions or live bookings.

## Work walkthrough

1. At 360 CSS px, operator01 sees one reserved assignment in Simrol at 06:00 IST on 12 June 2027. Expand Assignment details for request 41, version 3. Check T01 and the 100 h reading.
2. Choose operator02. No job details should remain visible. Return to the sample and advance the date twice. Returning twice should show exactly one assignment.
3. Repeat at 180 CSS px for a narrow reflow check. Real handset, Hindi glyphs and 200% device zoom still need C10 verification.

## A and B handoff

Use the [A01 agreement](../../../planning/docs/api-contracts.md#a01-handoff) and [OpenAPI v1.2 examples](../../../planning/docs/openapi.yaml). No interface change is proposed. The seed starts queued at version 2. The mock represents the **post-reservation** example with T01, R04 and OP01 (resources 1, 12 and 26). Tractor and rotavator are scenario labels from the booking, not extra Work fields.

- A owns reservation and one pending notice (8, request 41, booking, masked ***41). The Hindi body below replaces the example placeholder. A07 still needs to provide read_notice, claim_notice and record_result. Only dispatchers and owners can access message operations.
- B supplies scoped Work for the selected IST day, page 1, has_more false. Separate any active job from the paginated items. Only operator01 sees the assignment. Other operators get an empty list and a hidden-object response on lookup. Verify this server-side with B04 before live start.
- C owns rendering and provider handling. Review these examples with both owners before live integration. No new sign-off is implied.

## Notice 8 · synthetic preview only

> राम जी, आपकी बुकिंग पक्की है। ट्रैक्टर और रोटावेटर, 12 जून 2027, सुबह 6 बजे (भारतीय समय)। दर ₹1,000 प्रति घंटा। संदर्भ 41।

| Check | Local finding |
| --- | --- |
| Twilio Sandbox in C01 | SID, auth token and sender absent from the local .env. Sandbox access and membership unverified. |
| Meta adapter on Dev3 | WHATSAPP_* settings present in .env. The adapter expects WA_* at runtime. Confirm the deployment mapping and provider choice with A. |
| Demo contact | No DEMO_PHONE configured. The synthetic contact is never a recipient. |
| Consent and session | No current booking-specific consent, join or open window verified in this check. A previous test message cannot establish today's eligibility. |
| Send | Blocked. No provider call, delivery proof or credentials in this fixture. |

Before C07, privately verify opt-in, no withdrawal, joined allowlist, sender access and window or approved template for the chosen provider. A checks eligibility and suppresses stale notices under the gate. Only a fresh winning claim after commit can call the provider with explicit authorization. Replay returns an acknowledgement only. Persist the provider ID and outcome through A with a separate token. Refresh by stored ID only. Hold ambiguous outcomes for manual review. Never auto-resend. Keep live evidence private.

## Repeat checks from the repository root

Use the project Python environment and the OpenAPI validators from the Dockerfile. The browser test uses a separate Playwright Core install with NODE_PATH and CHROME_PATH configured. C01_SCREENSHOT optionally saves the preview outside the repository.

```sh
python -m mobile.tests.check_c01
python -m unittest desk.whatsapp.test_readiness desk.whatsapp.test_agent desk.whatsapp.test_providers
python -m desk.whatsapp.readiness
node mobile/tests/c01.cjs
```

The readiness command reads exported environment variables only. It never loads a .env file automatically or prints setting values. A complete configuration still requires private eligibility checks.
