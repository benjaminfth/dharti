# Farmer self-service

The portal uses a fixed left navigation rail on desktop with the current section highlighted. On phones the menu collapses above the page content and opens using the Farmer portal control. Register pages use one row per booking, field, job or bill with a linked detail view. Booking details show the requested work, field, time window, status and permitted actions. A farmer may revise an unassigned request while it remains in lead, queued or held state; the update uses the current request version under the shared write gate. Cancellation and rescheduling remain requests to dispatch, and reserved or started work cannot be directly edited. Lists use horizontal scrolling on narrow screens so the column values remain legible.

## Install the farmer app

Open the portal over HTTPS and choose Install app when the browser offers installation. On iPhone or iPad use Share, then Add to Home Screen. Localhost can be used for development. The app opens at `/farmer/` in its own window, and redirects to Login when the session expires.

The service worker has scope `/farmer/` and stores only a public bilingual connection-recovery page. Bookings, profiles, job photos, bills and form submissions use the server. Reconnect and retry when the recovery page appears. The farmer app reuses the existing Dharti app icons. Installation availability depends on browser and device support.

Staff and farmers use the same Login page. Django routes each account to its assigned role. Public registration creates an inactive account. A dispatcher or owner reviews the application and verifies identity before linking it to a new or existing farmer. A shared telephone number can identify possible matches. The reviewer selects the record.

The farmer directory under `/board/farmers/` supports assisted creation, access management and password recovery. Farmer onboarding accepts the explicitly requested password `12345`. Staff-issued credentials require a password change on first login. Session authentication, CSRF and normal password hashing apply.

## Login and support

Applicants who enter the correct password while waiting for review see their pending status. Applicants can also reopen Registration status in the browser used to submit the application. This page shows rejection decisions even after the rejected account's password has been disabled. The rental office handles recovery when the applicant no longer has that browser session.

The authentication pages read the rental office name and telephone from Business settings. Configure optional `RENTAL_SUPPORT_EMAIL`, `RENTAL_OFFICE_HOURS` and `RENTAL_SUPPORT_WHATSAPP` in the deployment environment. Supply the public WhatsApp support number with its country code. Each contact appears when configured.

Farmers can select English or हिन्दी on the public pages and save a preferred language under Profile. From the portal they can manage fields, request equipment, check bookings and jobs, view their own completion photos, report issues and view bills and payments. Dispatch reviews new requests before confirming a schedule.

`/farmer/tools/` lists the signed-in farmer’s small-tool bookings with tool type, requested date, state and a link to details. Farmers can cancel their own `lead`, `queued` or `held` booking only while it has no unreleased slot, job, charge or credit. The POST uses a current request version, a one-use UUID replay token, CSRF protection, ownership scoping and the shared write gate. The request row retains `cancelled_at`, `cancelled_by`, `cancellation_source` and an optional reason; the transaction also creates the standard audit event. Replays with the same key do not create another event. Assigned, started, financially committed, completed and previously cancelled requests stay in history and require staff review where applicable. The staff All requests register shows farmer cancellation source, actor, time and reason; active queues continue to select queued work only. No WhatsApp provider notification is triggered by this path. Tool custody, deposit refunds and late charges need rental ledger records that are absent on this branch. Job bills and receipts come from the charge and receipt tables. Razorpay checkout uses test mode.

## Farmer invoices, receipts and statements

The Bills & payments register derives invoice rows from existing `Charge` records and payment rows from individual `Receipt` records. Each page, print and PDF lookup is restricted to charges linked to the signed-in farmer. Invoice totals and quantities use the stored historical charge values; the page never recalculates a past charge from the current price list. Partial payments remain separate receipts and reduce the displayed balance. Due dates are sourced from the existing `Credit` record when one exists. If no due date is recorded, an unpaid amount is not labelled overdue. The account statement accepts a bounded reporting period and orders each invoice and payment to calculate opening, running and closing receivables. Rendering and exporting are GET-only and do not mutate financial data.

The current ledger schema has no tax, discount, cancellation/void, business address, or business logo fields. Invoice documents show zero tax and discount and clearly use the amount captured on the ledger charge. The HTML uses a Dharti wordmark and configured business name/contact; the PDF uses the same business details. ReportLab's built-in fonts cannot represent all Indic glyphs, so PDF text outside cp1252 is replaced; HTML retains the entered Unicode values. This should be revisited when a licensed Indic-capable font is added to the repository.

## Farmer profile

The farmer profile shows the database farmer ID, profile creation date, linked mobile, village/district and active portal state. Field, area, active booking, signed-job, billed and outstanding metrics come from the existing plot, request, job and ledger queries. Farmers may update only name, address and their English/Hindi portal language; phone and village remain office-managed because they identify the account and service location. Updates use the shared write gate, record version and audit event. The security section uses the existing current-password checked flow, password validators and post-change sign-out; only the sidebar exposes logout. Last login uses Django's successful-login timestamp.

Support requests are scoped by farmer and displayed as pending staff review or resolved, which are the only workflow states supported by `FarmerIssue`. Details can show a linked booking, job, invoice and staff response. The schema has no status history, alternative contact, email, communication preference, per-channel notification setting or explicit verified state. The profile does not invent these values or workflows.

## Installation and verification

Back up the target database and review the existing migration history with `python manage.py showmigrations desk`. Migrations 0010 and 0011 add farmer account links, registration review, portal intake and issues. Apply them using the project's usual migration workflow. Existing farmer accounts can be linked through the verified staff workflow.

The OpenAPI document lists farmer and staff routes, methods, roles and session requirements. State-changing forms use Django CSRF protection. Command forms carry a replay token and staff review forms carry the current version.

Verification uses `python manage.py test`, `python manage.py makemigrations --check --dry-run`, `python planning/docs/check_contract.py`, and the frontend's `npm run build`. Browser layout checks use synthetic Django-rendered pages, Hindi labels and headless Chrome at widths of 360, 768 and 1440 pixels. External checkout is covered with a mocked provider.
