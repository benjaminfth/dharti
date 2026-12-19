# WhatsApp integration review

**Dev3 update** — See the [backend and database handoff](whatsapp-handoff.md) for the Gemini processor, storage and booking contracts, configuration and release checks. The review below describes the original scaffold before the agent module was added. The callback still requires a worker to process committed messages.

A00 ships Django 5.2, PostgreSQL 16, Gunicorn, WhiteNoise, Compose and Django auth, sessions, content types and permissions. Only the rollback test exists. No product models, operational roles, gate, job runner, monitoring integration, business routes, React shell or PWA are installed. Field and ledger contain instructions. Planning prompts guide developers. Runtime prompts, agent orchestration, tools, skills, knowledge retrieval, speech and notification providers have no implementations.

The proposed directory contains Village, Farmer, Plot and Request. Notice is the planned booking outbox. Farmer.phone can repeat. Never infer an account from a matching number alone. A01 and A07 must supply verified binding, consent evidence, revocation, scoped claims and audited results. Keep separate inbound events keyed by sender account and provider message ID, including status in receipt keys. Retain only necessary content and establish deletion policy before enabling ingestion.

    Meta -> signed Django callback -> desk inbox -> scoped identity and STOP processing
        -> future agent with farmer-scoped history -> approved response -> Meta
    Reservation -> desk Notice -> eligible claim -> Meta -> status callback -> Notice
    React Messages -> dispatcher/owner checks -> desk services

Only the callback and transport are initial integration targets. Future work requires contract review. Add opt-out priority before dispatch, recheck verified consent per recipient at claim, rate limit and schedule through desk, use approved templates for campaigns, reconcile uncertain outcomes manually. Never retry an ambiguous POST. No authoritative alert feeds exist. C08 depends on A14 for React controls. No agricultural recommendations should be synthesized from booking fixtures.

## Synthetic staging only

Follow README setup. Rebuild web and run python manage.py migrate, check, makemigrations --check --dry-run and test desk.whatsapp inside web. Test PostgreSQL concurrent replays before release. Leave WA variables empty to disable intake. For staging, set WA_PHONE_ID to the Meta phone number ID, WA_VERIFY_TOKEN to a random challenge secret and WA_APP_SECRET to the app signing secret. Configure an allowlisted HTTPS host in ALLOWED_HOSTS, redact callback query strings and request bodies from logs and forward the unchanged body to /whatsapp/webhook/. Subscribe to messages. Configure WA_GRAPH_VERSION and WA_ACCESS_TOKEN only for authorized outbound use. See [Meta collection](https://www.postman.com/meta/whatsapp-business-platform/collection/wlk6lh4/whatsapp-cloud-api).

The callback stores phone numbers, message text and media references. Restrict access and use synthetic content only. It does not process STOP, fetch media or trigger replies. Status records are evidence only. No dispatch endpoint is exposed. Never pass HTTP or model input as a claim to submit. Eligibility flags must come from desk services. A provider acceptance ID does not prove delivery.
