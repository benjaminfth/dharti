# Farmer self-service

The portal uses a sidebar with the current section highlighted. On phones the menu collapses above the page content and opens using the Farmer portal control.

## Install the farmer app

Open the portal over HTTPS and choose Install app when the browser offers installation. On iPhone or iPad use Share, then Add to Home Screen. Localhost can be used for development. The app opens at `/farmer/` in its own window, and redirects to Login when the session expires.

The service worker has scope `/farmer/` and stores only a public bilingual connection-recovery page. Bookings, profiles, job photos, bills and form submissions use the server. Reconnect and retry when the recovery page appears. The farmer app reuses the existing Dharti app icons. Installation availability depends on browser and device support.

Staff and farmers use the same Login page. Django routes each account to its assigned role. Public registration creates an inactive account. A dispatcher or owner reviews the application and verifies identity before linking it to a new or existing farmer. A shared telephone number can identify possible matches. The reviewer selects the record.

The farmer directory under `/board/farmers/` supports assisted creation, access management and password recovery. Farmer onboarding accepts the explicitly requested password `12345`. Staff-issued credentials require a password change on first login. Session authentication, CSRF and normal password hashing apply.

## Login and support

Applicants who enter the correct password while waiting for review see their pending status. Applicants can also reopen Registration status in the browser used to submit the application. This page shows rejection decisions even after the rejected account's password has been disabled. The rental office handles recovery when the applicant no longer has that browser session.

The authentication pages read the rental office name and telephone from Business settings. Configure optional `RENTAL_SUPPORT_EMAIL`, `RENTAL_OFFICE_HOURS` and `RENTAL_SUPPORT_WHATSAPP` in the deployment environment. Supply the public WhatsApp support number with its country code. Each contact appears when configured.

Farmers can select English or हिन्दी on the public pages and save a preferred language under Profile. From the portal they can manage fields, request equipment, check bookings and jobs, view their own completion photos, report issues and view bills and payments. Dispatch reviews new requests before confirming a schedule.

`/farmer/tools/` lists the signed-in farmer’s small-tool bookings with tool type, requested date, state and a link to details. Tool custody, deposit refunds and late charges need rental ledger records that are absent on this branch. Job bills and receipts come from the charge and receipt tables. Razorpay checkout uses test mode.

## Installation and verification

Back up the target database and review the existing migration history with `python manage.py showmigrations desk`. Migrations 0010 and 0011 add farmer account links, registration review, portal intake and issues. Apply them using the project's usual migration workflow. Existing farmer accounts can be linked through the verified staff workflow.

The OpenAPI document lists farmer and staff routes, methods, roles and session requirements. State-changing forms use Django CSRF protection. Command forms carry a replay token and staff review forms carry the current version.

Verification uses `python manage.py test`, `python manage.py makemigrations --check --dry-run`, `python planning/docs/check_contract.py`, and the frontend's `npm run build`. Browser layout checks use synthetic Django-rendered pages, Hindi labels and headless Chrome at widths of 360, 768 and 1440 pixels. External checkout is covered with a mocked provider.
