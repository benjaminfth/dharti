# Digital Khata & Accounts Receivable Implementation Report

## 1. Initial Feature Audit

| Feature | Existing State | Classification |
|---|---|---|
| Individual Farmer Financial Ledger | `ledger.Charge` & `ledger.Receipt` existed; `desk.farmer_billing.statement_data` only served the Farmer Portal with charges + receipts (no adjustments, reversals, write-offs, audit refs, or staff ledger view). | Partially implemented |
| Farmer-Wise Financial Summary | `ledger.views.bills` returned only `due` / `credit` totals per farmer. Missing original charges, billing adjustments, net billed, valid payments, reversals, overdue, written-off, unpaid/partial counts, last payment date, oldest outstanding invoice. | Partially implemented |
| Unpaid & Partially Paid Invoices | `ledger.views.collections` returned minimal open charges; no centralized staff invoice listing with filters, separate overdue condition, or clickable invoice detail page. | Partially implemented |
| Village-Wise Outstanding Balances | `ledger.credit.village_exposure` returned village id, name, and total due only. Missing farmer counts, net billed, payments, overdue, collection %, oldest invoice, drill-down, date filter, CSV export. | Partially implemented |
| WhatsApp Payment Reminders | `desk.models.Notice`, `desk.notices.enqueue_reminder`, `desk.messaging`, `desk.whatsapp.delivery.Sandbox`, and `desk.whatsapp.cloud.submit` existed. Lacked English/Hindi templates, consolidated farmer/bulk/village reminders, min-interval/max-attempt rules, opt-out check in Khata flow. | Partially implemented |
| Reminder History | `desk.models.Notice` stored transport state only. Missing explicit farmer link, outstanding amount snapshot, language, template ref, reminder type, manual/automated source, failure reason, retry count, and dedicated UI views. | Partially implemented |
| Farmer Account Statement | Farmer portal had HTML/PDF statement; staff view (`Statement.tsx`) lacked date-range filter, opening balance, chronological ledger, CSV export, and full A4 print layout. | Partially implemented |
| Payment Due Dates | `ledger.models.Credit` stored a single mutable due date per `Request` with no change history, term type, or reason tracking. | Partially implemented |
| Overdue Payment Tracking | Computed only inside `desk.farmer_billing.invoice_data`, conflating `Overdue` with payment status (`Unpaid` / `Partially paid`). No centralized overdue metrics or separate "No due date" bucket. | Partially implemented |
| Receivables Ageing Report | Not present. | Missing |
| Automated Reminder Scheduling | No policy model or scheduled management command existed. | Missing |
| Farmer Credit Limits | Not present. | Missing |
| Bad Debt & Write-Off Management | Not present. | Missing |
| Adjustments / Credit Notes / Payment Reversals | Not present (`Charge` and `Receipt` are append-only). | Missing |
| Tool Rental Damage & Deposits | `field.models.Loan` tracked refundable deposit (`₹1,000`), damage, and refund. `Charge.kind` did not allow `tool_damage`. | Partially implemented |
| ERP Finance Frontend | `Billing.tsx` rendered a minimal standalone header rather than the full Dharti sidebar ERP shell; no Finance tabs. | Partially implemented |
| Roles & Permissions | `shared.permissions.require_role` (`O`, `D`, `F`, `M`, `Farmer`) enforced across backend views. | Complete (extended for Owner-only write-off/credit/policy controls) |
| English / Hindi Localization | `desk/farmer_language.py` & `desk/templatetags/portal_language.py` operational on Farmer Portal. | Complete (extended with new Khata terms) |

---

## 2. Feature-by-Feature Completion Status

### P0 — Core Digital Khata & Receivables
1. **Farmer Financial Ledger (`ledger/khata.py`)**: Complete. Chronological Digital Khata automatically reflects `work`, `tool_base`, `tool_late`, `tool_damage` charges, Cash/UPI/Razorpay Test receipts, credit notes, debit adjustments, payment reversals, write-offs, write-off reversals, and write-off recoveries with running balance, recorded-by actor, and audit reference. Refundable tool security deposits (`field.Loan`) are displayed separately and excluded from ordinary receivables.
2. **Farmer-Wise Financial Summaries (`ledger/khata.py`)**: Complete. Calculates original charges, billing adjustments, net billed, valid payments, reversals, outstanding receivables, overdue amount, unallocated credit, written-off amount, unpaid/partially paid/paid/written-off counts, collection %, last payment date, oldest outstanding invoice, and credit status. Pure `Decimal` arithmetic throughout.
3. **Outstanding Invoice Tracking (`ledger/khata.py`, `ledger/khata_views.py`)**: Complete. Centralized ERP listing with search, farmer, village, payment status (`Unpaid`, `Partially paid`, `Paid`, `Written off`, `Cancelled`), separate overdue filter (`yes`, `no`, `no_due_date`), service type, invoice date range, due date range, and outstanding amount range. Clickable rows navigate to `/finance/invoices/<id>/`.
4. **Village-Wise Receivables (`ledger/khata.py`, `ledger/khata_views.py`)**: Complete. Aggregates registered farmers, farmers with dues, net billed, payments received, written-off, outstanding, overdue, collection %, and oldest outstanding invoice per village. Supports date-range filtering, CSV export, and drill-down (`Village → Farmer → Invoice → Payment history`).
5. **WhatsApp Payment Reminders (`ledger/reminders.py`)**: Complete (queue & transport reuse). Supports individual invoice, consolidated farmer, bulk selected farmers, and village-level reminders in English and Hindi (matching the requested Hindi format). Recalculates live balances under the write gate, blocks paid/cancelled/written-off invoices, validates phone numbers, respects WhatsApp STOP opt-outs (`WhatsAppEvent`), and enforces min-interval & max-attempt rules. Reuses `desk.models.Notice` as the single transport queue without modifying `desk/whatsapp/`.
6. **Reminder History (`ledger/models.py:ReminderLog`, `ledger/reminders.py`)**: Complete. Persists farmer, invoice/consolidated ref, outstanding snapshot, language, template ref, body, type, source (manual/automated), initiating user, requested/sent timestamps, provider ref, status (`pending`, `submitted`, `sent`, `delivered`, `failed`, `skipped`), failure reason, and retry count. Delivery status syncs strictly from `desk.Notice` and never marks queued messages as delivered.
7. **Printable Account Statements (`/finance/farmers/<id>/statement/`, `/farmer/statement/`)**: Complete. Professional A4 print layout (`@media print` hides nav/buttons/chrome), custom date ranges with true opening balance (never resets running balance to zero), PDF export (`reportlab`), and CSV export for both staff and farmers.

### P1 — Due Dates, Overdue, Ageing & Automation
8. **Payment Due Dates (`ledger/credit.py`, `CreditTermHistory`)**: Complete. Supports immediate, deferred, and custom terms while preserving historical due dates, term type, reason, actor, and audit event ID. Existing invoices without a `Credit` record are never given an arbitrary deadline silently.
9. **Overdue Payment Tracking (`ledger/khata.py`)**: Complete. Overdue is evaluated as an independent boolean (`outstanding > 0 and due_date < localdate() and status not in ("Cancelled", "Written off", "Paid")`). Invoices without a due date are classified separately as `"No due date assigned"`.
10. **Receivables Ageing Report (`ledger/khata.py`, `ledger/khata_views.py`)**: Complete. Default buckets: `Not yet due`, `1–30 days overdue`, `31–60 days overdue`, `61–90 days overdue`, `More than 90 days overdue`, `No due date assigned`. Groupable by Farmer, Village, or Invoice. Supports historical `as_of` date calculation, print view, and CSV export. Reconciles strictly to total open receivables.
11. **Automated Reminder Scheduling (`ledger/models.py:ReminderPolicy`, `send_payment_reminders`)**: Complete command & policy. Idempotent Django management command `python manage.py send_payment_reminders` (supports `--dry-run` and `--force`). No Celery or Redis added. Disabled by default until enabled by Owner in Finance → Reminder History and executed via cron/systemd timer/Task Scheduler.

### P2 — Credit Limits & Bad Debt Write-Offs
12. **Farmer Credit Limits (`FarmerCreditLimit`, `CreditLimitHistory`, `ledger/adjustments.py`)**: Complete. Optional per-farmer limit, current exposure, available credit, utilization %, warning/at-limit/exceeded states (warns staff without blocking bookings), Owner-only edits with mandatory reason & audit history.
13. **Bad Debt & Write-Off Management (`Adjustment`, `ledger/adjustments.py`)**: Complete. Supports full/partial write-offs, Dispatcher request → Owner approve/reject, Owner direct approve, authorized reversal (`write_off_reversal`), and subsequent recovery (`write_off_recovery` + `write_off_reversal` + real `Receipt`). Preserves original invoice and payment history; never marks written-off invoices as Paid; never creates a `Receipt` for a write-off; prevents concurrent overpayment/over-write-off under the `Gate` row lock. Documented as operational receivables adjustments (not full double-entry GL accounting).

---

## 3. Existing Functionality Reused
- `ledger.models.Charge`, `Receipt`, `Credit`, `Attempt`, `Wage`, `Commitment`
- `ledger.receivables.record_payment` & `scoped_charges`
- `ledger.checkout_posting.ensure_collectible` & `post_capture`
- `ledger.credit.set_terms` (extended with `CreditTermHistory` while preserving existing payload compatibility)
- `shared.commands.execute` & `Gate` row lock (every write command is transactional, idempotent, and audited in `desk.Event`)
- `shared.permissions.require_role`
- `desk.models.Farmer`, `Village`, `Request`, `Notice`, `WhatsAppEvent`, `Business`
- `desk.farmer_billing.pdf_response` & `business_info`
- `desk.templatetags.portal_language` (English/Hindi localization)
- Existing React 19 / TypeScript / Vite / Lucide ERP shell and CSS design tokens

---

## 4. Modified and Newly Created Files

### Created
- `ledger/migrations/0008_adjustment_creditlimithistory_credittermhistory_and_more.py`
- `ledger/khata.py`
- `ledger/adjustments.py`
- `ledger/reminders.py`
- `ledger/khata_views.py`
- `ledger/management/__init__.py`
- `ledger/management/commands/__init__.py`
- `ledger/management/commands/send_payment_reminders.py`
- `ledger/tests/__init__.py`
- `ledger/tests/test_digital_khata.py`
- `frontend/src/Khata.tsx`
- `frontend/src/khata.css`
- `docs/digital-khata-implementation.md`

### Modified
- `ledger/models.py` — added `tool_damage` charge kind, indexes, `Adjustment`, `CreditTermHistory`, `FarmerCreditLimit`, `CreditLimitHistory`, `ReminderPolicy`, `ReminderLog`
- `ledger/receivables.py` — updated `balances()` to incorporate approved adjustments & write-offs
- `ledger/checkout_posting.py` — updated capture validation to use adjusted `balances()`
- `ledger/credit.py` — added `term_type`, `reason`, and `CreditTermHistory` logging
- `ledger/owner_report.py` — aligned closing village exposure with approved adjustments
- `ledger/urls.py` — registered all `/finance/` routes
- `desk/farmer_billing.py` — backed `invoice_data()`, `summary()`, and `statement_data()` by `ledger.khata` with `include_internal=False`
- `desk/farmer_portal.py` — added `"Written off"` filter, separate `Overdue` filter compatibility, and `/farmer/statement/csv/`
- `desk/farmer_urls.py` — registered `farmer/statement/csv/`
- `desk/templatetags/portal_language.py` — added Hindi labels for new Khata concepts
- `templates/farmer_billing.html` — added separate overdue badge/days, CSV statement download, `"Written off"` filter
- `templates/farmer_detail.html` — added links to farmer Digital Khata and account statement
- `frontend/src/data.ts`, `frontend/src/main.tsx`, `frontend/src/OwnerReport.tsx`, `frontend/src/Billing.tsx` — integrated `Khata` and added **Finance & Khata** sidebar navigation

---

## 5. Financial Calculation Rules

For every `Charge` (invoice):
- `net_billed = original_amount + debit_adjustments - credit_notes`
- `valid_payments = sum(Receipt.amount) - payment_reversals`
- `net_written_off = write_offs - write_off_reversals`
- `collectible_outstanding = max(0, net_billed - valid_payments - net_written_off)`
- `is_overdue = (collectible_outstanding > 0) and (due_date is not None) and (due_date < localdate()) and (status not in ("Paid", "Written off", "Cancelled"))`
- Refundable security deposits (`field.models.Loan.deposit`) remain strictly separate from ordinary receivables.
- All monetary arithmetic uses Python `Decimal` rounded to `0.01` (`ROUND_HALF_UP`).
- Note: Write-offs are operational receivables adjustments, not full double-entry general ledger journal entries.

---

## 6. Reminder Scheduling Configuration

Run the idempotent scheduler command from the app container/host:

```sh
# Preview eligible reminders without saving or queuing
python manage.py send_payment_reminders --dry-run

# Production cron example (daily at 09:00 IST)
0 9 * * * cd /app && python manage.py send_payment_reminders
```

Configure policy settings in **Finance & Khata → Reminder History** (Owner only). Automated reminders remain **disabled by default** until explicitly enabled by the Owner and scheduled in the deployment host.

---

## 7. Automated Test & Verification Results

### Executed Checks
1. **Frontend TypeScript + Vite build**: `npm --prefix frontend run build` — **PASSED** (`tsc --noEmit && vite build`, built in 112ms).
2. **OpenAPI contract check**: `python planning/docs/check_contract.py` — **PASSED** (`118 paths validated with examples, roles and negative cases.`).
3. **Migration drift check**: `python manage.py makemigrations --check --dry-run` — **PASSED** (`No changes detected`).
4. **Targeted + Regression Suite**: `ledger.tests.test_digital_khata`, `field.tests.test_b20`, `field.tests.test_b21`, `field.tests.test_b24`, `field.tests.test_b25`, `desk.tests.test_farmer_portal` — **37 / 37 PASSED** in 2.157s (plus expanded `test_digital_khata.py`: **10 / 10 PASSED** in 0.673s).
5. **Full Docker Compose Verification**: `docker compose up -d --build --wait` — **PASSED** (`exit 0`). Full `verify` container ran `check_contract.py` (118 paths validated), `manage.py check --database default` (0 issues), `makemigrations --check --dry-run` (no changes), **175 / 175 tests passed in 22.385s**, applied `ledger.0008_adjustment_creditlimithistory_credittermhistory_and_more`, verified `migrate --check` and `Gate(pk=1)`. Live health check `GET /health/` returned `{"ok": true}`, `GET /login/` returned `200`, and unauthenticated `GET /finance/` returned `401`.

### End-to-End Acceptance Scenario (§19) Verification
Verified automatically in `DigitalKhataTests.test_section_19_end_to_end_acceptance_scenario`:
- Farmer **Ram** in **Simrol** village with Inv 1 (`₹3,000`), Inv 2 (`₹1,800`), Inv 3 (`₹900`).
- Payments: Cash `₹1,000` (Inv 1), Razorpay Test `₹500` (Inv 1), UPI `₹1,800` (Inv 2).
- Verified totals: Original charges `₹5,700.00`, Valid payments `₹3,300.00`, Outstanding `₹2,400.00` (Inv 1 `₹1,500.00`, Inv 2 `₹0.00`, Inv 3 `₹900.00`).
- Verified Simrol village outstanding = `₹2,400.00`.
- Verified paid Inv 2 reminder rejected (`409`); consolidated Hindi reminder queued for `₹2,400.00` and duplicate blocked (`409`).
- Verified ageing buckets (Inv 1 = 15d OD, Inv 3 = 45d OD): `1–30 days = ₹1,500.00`, `31–60 days = ₹900.00`, total overdue = `₹2,400.00`.
- Verified `₹400.00` partial write-off on Inv 3: original charges remain `₹5,700.00`, valid payments remain `₹3,300.00`, written-off = `₹400.00`, collectible outstanding = `₹2,000.00`, Inv 3 remaining = `₹500.00`, no `Receipt` created for the write-off, audit event persisted.

---

## 8. Remaining Limitations & Honest Notes
- **Live WhatsApp / Razorpay delivery**: Queued reminder transport relies on existing `desk.models.Notice` and configured Twilio Sandbox or Meta Cloud API credentials (`desk/whatsapp/`). No live external messages were sent during automated verification.
- **Automated reminder cron**: The `send_payment_reminders` command is implemented and verified idempotent, but no external cron/systemd timer is installed inside the container by default. Configure the host scheduler in production before claiming live unattended reminders.
- **Double-entry accounting**: Bad-debt write-offs and adjustments are implemented as operational receivables adjustments backed by immutable `Adjustment` rows and `desk.Event` audit logs rather than a full double-entry general ledger (chart of accounts / trial balance).
- **Screenshots**: Visual screenshots were not captured inside this CLI execution; UI layout reuses Dharti's tested CSS tokens and Vite bundle verified by `tsc --noEmit && vite build` and Django HTTP 200 checks across all views.
- **Unrelated workspace changes preserved**: Existing uncommitted changes from the prior multi-service booking work (`desk/bundles.py`, `field/tools.py`, `field/custody.py`, `desk/migrations/0014–0015`, `field/migrations/0007`, `templates/farmer_order_editor.html`) were preserved intact.
