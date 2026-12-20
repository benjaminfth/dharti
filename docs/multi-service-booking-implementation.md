# Multi-Service Equipment Booking System Redesign — Implementation Report

## 1. Initial Implementation Findings

- **Previous workflow**: `/farmer/equipment/` rendered a flat catalogue table where selecting a service navigated to `/farmer/bookings/new/?service=<key>`, allowing only one service request per submission.
- **Reusable core**: `desk.models.Request` already held the full operational lifecycle (`lead`, `queued`, `reserved`, `held`, `running`, `out`, `done`, `cancelled`), scheduling slots (`Slot`), cancellation metadata (`cancelled_at`, `cancelled_by`, `cancellation_source`, `cancellation_reason`), and billing links (`field.Job`, `ledger.Charge`).
- **Missing pieces**: No parent `BookingOrder` grouping, no `requested_quantity` or `estimated_amount` on `Request`, no multi-service line editor or review step, no multi-tool bundle reservation/custody support (`Loan.request` was a `OneToOneField`), no availability bottleneck guidance, and no parent order visibility in Dispatcher/Owner dashboards.

---

## 2. Architecture & Schema Changes

Introduced a clean parent-child model without duplicating `Request`, scheduling, or billing entities:

- **Parent (`desk.models.BookingOrder`)**: stores `farmer`, `phone`, `channel`, `note`, `created_at`, `updated_at`, `submitted_by`, `event_id`. Its overall status (`Submitted`, `Awaiting assignment`, `Partially scheduled`, `Scheduled`, `In progress`, `Partially completed`, `Completed`, `Partially cancelled`, `Cancelled`) is derived deterministically from its child `Request` rows.
- **Children (`desk.models.Request`)**: extended with nullable `order` (FK `BookingOrder`), `requested_quantity` (Decimal), `estimated_amount` (Decimal), `alternative_date` (Date), and `prerequisite` (self-FK), plus DB check constraints `request_positive_quantity` and `request_nonnegative_estimate`.
- **Multi-tool loans (`field.models.Loan`)**: changed `Loan.request` from `OneToOneField` to `ForeignKey` so a single tool booking with `requested_quantity > 1` reserves N tools, issues N physical `Loan` records (each with its separate ₹1,000 refundable deposit), and bills `Number of tools × Rental days × Daily rate` upon return of all units.
- **Backfill migration (`desk/migrations/0017_backfill_booking_orders.py`)**: wraps existing farmer `Request` rows without an order into single-line `BookingOrder`s while preserving all `Request.pk`, slots, jobs, and charges.

---

## 3. Existing Functionality Reused

- `desk.models.Request`, `Slot`, `EquipmentType`, `Resource`, `Business`, `Deal`, `Plot`, `Notice`
- `desk.booking` (`reserve`, `cancel`, `hold`, `cancel_farmer`, `disrupt`, `complete`)
- `desk.bundles` (`KINDS`, `interval`, `overlaps`, `unavailable`)
- `shared.commands.execute` (`Gate` row lock, `Idempotency-Key` replay safety, `desk.Event` audit log)
- `field.custody` (`checkout`, `return_tool`) and `ledger.posting` (`post_work`, `post_tool`)
- `desk.templatetags.portal_language` (English/Hindi localization) and `farmer_base.html` PWA shell

---

## 4. Modified & Newly Created Files

### Created
- `desk/booking_orders.py` — active service catalogue, live availability guidance, authoritative server-side Decimal pricing & validation, derived order status, and atomic `create_booking_order()`.
- `templates/farmer_order_editor.html` — unified ERP-style multi-service order editor, expandable details drawer, draft preservation in `sessionStorage`, live availability check, totals & separate deposit panel, and pre-submit Review step.
- `desk/migrations/0014_booking_order.py`, `0015_request_estimate_constraint.py`, `0016_bookingorder_channel_bookingorder_event_id_and_more.py`, `0017_backfill_booking_orders.py`
- `field/migrations/0007_multi_tool_loan.py`
- `desk/tests/test_multi_service_booking.py`
- `docs/multi-service-booking-implementation.md`

### Modified
- `desk/models.py` — added `BookingOrder` and `Request` multi-service fields/constraints.
- `desk/bundles.py` — added multi-tool bundle validation (`expected_count = int(row.requested_quantity or 1)`).
- `desk/booking.py` — updated `enqueue_reaper()` to avoid duplicate automatic straw reaper requests when a farmer already requested a dependent reaper line.
- `desk/notices.py` — added `enqueue_order_ack()` for consolidated English/Hindi order acknowledgements.
- `desk/farmer_portal.py` & `desk/farmer_urls.py` — redesigned `/farmer/equipment/`, added `/farmer/equipment/availability/` and `/farmer/orders/<id>/`, updated `/farmer/bookings/` for order-grouped views & filters while preserving individual booking details and cancellation.
- `desk/queries.py`, `desk/views.py`, `desk/urls.py` — added `order_ref`, `requested_quantity`, `estimated_amount`, `siblings`, `owner_orders` pipeline summary, and `/board/orders/<id>/`.
- `field/models.py`, `field/custody.py`, `field/tools.py`, `ledger/posting.py` — multi-unit tool checkout, return, and billing aggregation.
- `templates/farmer_portal.html`, `templates/farmer_base.html`, `desk/templatetags/portal_language.py` — order confirmation, order detail, redesigned bookings register, logout draft cleanup, Hindi labels.
- `frontend/src/data.ts`, `frontend/src/Intake.tsx`, `frontend/src/Queue.tsx`, `frontend/src/Booking.tsx`, `frontend/src/main.tsx` — Dispatcher order badges, sibling line visibility, prefilled portal intake defaults, multi-tool resource pickers, and Owner pipeline summary.

---

## 5. Endpoints

- `GET/POST /farmer/equipment/` — Unified multi-service booking order page & atomic JSON/form submission
- `GET /farmer/equipment/availability/` — Advisory availability check (`Potentially available`, `Limited availability`, `Currently unavailable`, `Maintenance or breakdown restrictions`, `Availability to be confirmed`)
- `GET /farmer/orders/<id>/` — Booking order confirmation & details (farmer-scoped)
- `GET /farmer/bookings/` — Grouped Booking Orders + individual booking lines with filters (`q`, `service`, `state`, `req_from`, `req_to`, `sub_from`, `sub_to`)
- `GET /board/orders/<id>/` — Staff (`DO`) parent order detail JSON

---

## 6. Lifecycle, Scheduling, Cancellation & Billing Rules

- **Order vs Line Lifecycle**: Orders never get reserved, executed, or billed as a unit; each child `Request` transitions independently (`lead → queued → reserved → running/out → done/cancelled`).
- **Dispatcher Scheduling**: Lines enter dispatch with equal FIFO priority based on `created_at` and `pk`. Multi-service orders do not jump ahead of older requests.
- **Cancellation**: Available exclusively inside `/farmer/bookings/<line_id>/` for eligible unassigned, unbilled lines. Cancelling one line updates the parent `BookingOrder` derived status without cancelling sibling lines.
- **Billing**: Estimates are indicative only and never posted as `Charge` revenue. Actual invoices are posted solely by `post_work` (on signed `Job` completion) and `post_tool` (after all `Loan` units return).

---

## 7. Security & Authorization

- Ownership verified on every farmer endpoint (`farmer_required`, `BookingOrder.objects.filter(farmer=farmer)`, `Plot.objects.filter(farmer=farmer)`).
- Authoritative server-side pricing ignores any client-submitted rates/estimates.
- All mutations run under `shared.commands.execute` with `Gate` row lock, `Idempotency-Key`, and CSRF protection.
- `board/orders/<id>/` restricted to `DO` (`403` for farmers/operators).

---

## 8. Automated & End-to-End Verification

- **Frontend build**: `npm --prefix frontend run build` (`tsc --noEmit && vite build`) — passed in 116ms.
- **Multi-service booking + regression suite**: `43 / 43` tests passed in `5.115s`, including:
  - **§26 End-to-End Acceptance Scenario**: 4-line order (`Rotavator 3h @ ₹1,000 = ₹3,000`, `Seed Drill 2ac @ ₹900 = ₹1,800`, `Combine 4ac @ ₹2,000 = ₹8,000`, `Sprayer 2 units × 3d @ ₹300 = ₹1,800`) → known subtotal `₹14,600.00`, separate refundable deposit `₹2,000.00`, 1 `BookingOrder`, 4 `Request`s, 1 consolidated `order_ack` `Notice`, independent Dispatcher scheduling, single-line Farmer cancellation without affecting siblings, mixed derived statuses (`Submitted → Partially scheduled → Partially completed`), and `Charge` created only for completed work (`₹3,000.00`).
  - **Straw Reaper unknown rate**: verified `Rate to be confirmed` and incomplete subtotal display.
  - **Multi-tool checkout/return**: verified 2 physical `Loan`s issued and `₹1,800.00` billed once both return.
  - **Atomic rollback, IDOR, rate tampering, bottleneck availability, duplicate auto-reaper prevention, Hindi localization, and Owner pipeline vs revenue separation**.
- **Full Docker Compose Verification**: `docker compose up -d --build --wait` — **PASSED** (`exit 0`). Full `verify` container ran `check_contract.py` (118 paths validated), `manage.py check --database default` (0 issues), `makemigrations --check --dry-run` (no changes), **181 / 181 tests passed in 22.299s**, applied `desk.0016_bookingorder_channel_bookingorder_event_id_and_more` and `desk.0017_backfill_booking_orders`, and verified `migrate --check` and `Gate(pk=1)`. Live checks: `GET /health/` → `{"ok": true}`, `GET /login/` → `200`, unauthenticated `GET /farmer/equipment/` → `302`.

---

## 9. Remaining Limitations

- Live external WhatsApp delivery is not invoked during automated tests; consolidated `order_ack` notices are persisted cleanly in `desk.models.Notice`.
- Browser visual screenshots were not captured inside this CLI environment.
