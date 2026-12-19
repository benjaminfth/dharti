# Release and integration runbook

Planning only. These commands describe the intended repository after implementation. No accounts, keys, remote host or provider tests are assumed available.

```mermaid
flowchart TD
  Phone[Work and Cash PWA] --> HTTPS[HTTPS ingress]
  Laptop --> HTTPS
  HTTPS --> App[One Gunicorn Django release]
  App --> DB[(Private PostgreSQL)]
  App --> Twilio[WhatsApp Sandbox]
  App --> Test[Razorpay Test API]
  Laptop --> Checkout[Standard Checkout]
  Phone -. Trusted LAN only .-> Backup
  Laptop --> Backup[Local Django and Postgres copy]
```

### Setup

A secures an existing Python host with HTTPS, environment secrets and a private persistent Postgres database at H1. Use a local laptop first if unavailable. A pins Django, psycopg, database URL parser, Gunicorn, WhiteNoise, Pillow, Twilio and Razorpay SDKs after a clean install. WhiteNoise serves collected static assets. No externally hosted UI fonts or CSS.

| Variables | Contract |
|---|---|
| DJANGO_SECRET_KEY, DATABASE_URL | Unique random secret and private PostgreSQL URL, separate per environment |
| DJANGO_DEBUG, ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS | False outside isolated local development, explicit hostnames and HTTPS origins |
| DEMO_MODE, DEMO_PASSWORD, SEASON_START, SEASON_END, WAGE_RATE | Demo flag, disposable seed secret, ISO dates with exclusive end, hourly INR |
| TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_WHATSAPP_FROM, DEMO_PHONE | Sandbox credentials, sender and single consented joined number. No arbitrary recipients |
| RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET | Require rzp_test_ prefix, reject live keys. Only public key ID goes to browser |

Set Asia/Kolkata business timezone and timezone-aware storage. Export variables through local shell or host secret manager. Avoid history and version control. Example after creating a database role with local privileges, from repository root on macOS/Linux with Python and PostgreSQL installed.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
createdb dharti_demo
# Set DATABASE_URL to the database just created
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --noinput
python manage.py seed_demo --scenario monsoon
python manage.py test desk field ledger integration
python manage.py runserver 127.0.0.1:8000
```

Owners generate changes with python manage.py makemigrations desk (or field or ledger) on their own branch. Ensure test DB creation rights locally. Seed command is demo-only, repeatable by stable fixture keys and refuses production. Use a new demo database for a clean scenario, never flush a shared one.

### Hosted release

H3 targets local login. Use a pre-existing trusted route for H6 if available. H4 adds the seeded gate for health. A prepares hosted access by H9. At H18 pin green commit and install locked dependencies. Back up DB privately, check migration plan, run migrate once, collect static assets, then switch release. Keep previous release and matched DB available.

```bash
python manage.py check --deploy
python manage.py migrate --plan
python manage.py migrate --noinput
python manage.py collectstatic --noinput
gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-8000}" --workers 2
```

Check GET /health/ returns 200 {"ok":true} only with reachable DB and gate. Verify login, static assets, reserve collision, upload, print, test payment and phone. On failure revert release and use matched backup. Local fallback uses preinstalled dependencies and seeded local DB on presenter laptop. Test phone over trusted HTTPS or use laptop file upload. Do not expose development server publicly.

### Live message protocol · A

Use [Twilio WhatsApp Sandbox](https://www.twilio.com/docs/whatsapp/sandbox) and [session rules](https://www.twilio.com/docs/whatsapp/quickstart). Check account eligibility, limits, trial recipient restrictions and costs at H0. Obtain consent and join from the demo handset. Send fresh inbound “नमस्ते” before rehearsal to open the 24-hour free-form window. Outside that window use an approved template or request a new inbound message. Sandbox membership can expire. Rejoin before demo. It cannot serve arbitrary farmers.

Each reservation enqueues a notice atomically. Staff click Send after checking the preview. Lock pending → sending, commit, call SDK with bounded timeout, then store SID and provider status in a second transaction. Refresh via SID, record delivered/read separately from queued/sent. Timeout with unknown outcome → uncertain, reconcile provider console before retry. Definitive failure → failed with safe reason. Never redirect all seed contacts to one device. Only the consented demo farmer gets live texts. Other records stay pending. If down, show queued Hindi and previously captured proof with permission. A manual phone message is a degraded fallback.

### Simulated money · B

Follow [Razorpay Standard Checkout](https://razorpay.com/docs/payments/payment-gateway/web-integration/standard/integration-steps/). Configure test auto-capture, validate with an available test instrument. Order command persists creating attempt under gate and blocks other collections on that line. After commit create test order server-side in integer paise, receipt tied to attempt. Save order ID and state ready. Render checkout only on collections page with public test key, order ID and server amount. Use JS handler to POST returned fields with session and CSRF. No public webhook required for this demo.

Compare returned order ID with stored order. Use official SDK verification with stored ID, returned payment ID and signature. Fetch payment server-side outside lock, require matching order, amount, INR and captured status. Reacquire gate, recheck charge balance and attempt, insert unique receipt and mark posted atomically. Treat auth-only as pending. Reject invalid signature. Duplicate verification cannot credit twice. Do not store card data or signatures. Provider command acknowledgement identifies durable local attempt or notice, reload page for final external state. Network ambiguity → review, block repayment, inspect test dashboard. Resume verification with valid evidence only. Lost handler without proof requires manual reconciliation outside demo, never force success. Definitive order creation failure may release hold. Use a separate fixture for offline cash demo and disclose provider outage.

### Operator distribution

Use [the mobile release checklist](mobile-deployment.md) for both install and browser smoke tests. C supplies mobile assets and verifies their distribution. A ships approved assets with the same static collection. The local environment is an independent rehearsal dataset. Never switch databases mid-transaction.
