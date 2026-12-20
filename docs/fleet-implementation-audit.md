# Fleet Management — Existing Implementation Audit

Date: 2026-12-20  
Scope: Dharti ERP (`field`, `desk`, `ledger`, `frontend`, `mobile`)

## Summary Matrix

| # | Feature | Status | Existing Files | Key Gaps |
|---|---|---|---|---|
| 1 | Engine-hour tracking | PARTIAL | `field/models.py` (`Machine`, `Job`), `field/services.py`, `field/fleet.py` | No meter history log, no audited manual correction, no powered vs attachment summary or last-updated timestamp |
| 2 | Machine-wise job history | PARTIAL | `field/models.py` (`Job`), `desk/models.py` (`Slot`, `Request`) | No machine detail job-history endpoint/UI with search, date-range/status filters, or linked charges |
| 3 | Fuel entry & fuel history | PARTIAL | `field/models.py` (`Fill`), `field/services.py` (`record_fuel`), `field/views.py` | No staff non-job fuel entry, no unit price/refuel date/meter/notes, no fleet fuel log or machine fuel tab |
| 4 | Preventive maintenance scheduling | PARTIAL | `field/models.py` (`Machine`, `Service`), `field/maintenance.py` | No interval config endpoint, no scheduled work orders (`scheduled`/`in_progress`/`completed`/`cancelled`), no service-window slot blocking |
| 5 | Maintenance alerts | PARTIAL | `field/fleet.py` (inline `overdue`/`approaching <= 10`) | Hardcoded 10h threshold, no deduplicated persistent alerts, no open-breakdown/scheduled-reminder unification |
| 6 | Affected booking rescheduling | PARTIAL | `desk/booking.py` (`disrupt`), `field/fleet.py` (`report`) | Backend releases slots & queues requests with `change` notice, but no Fleet/Fault UI showing affected bookings, priority, or compatible alternatives |
| 7 | Spare parts inventory | PARTIAL | `field/models.py` (`Part`, `Movement`), `field/maintenance.py` (`move_part`) | No part creation/editing UI, missing description/category/compatible types/unit/unit cost/active flag, no historical unit cost snapshot on `Movement`, no part detail page |
| 8 | Low-stock alerts | BROKEN / PARTIAL | `frontend/src/Fleet.tsx` (`balance < minimum`) | Uses `< minimum` instead of `<= minimum`; does not separate out-of-stock (`0`) from low stock (`1..minimum`); no persistent alert counts/filter |
| 9 | Repair expense tracking | PARTIAL | `field/models.py` (`Service.cost`, `Fault`) | No itemized repair expenses (parts cost, labour, external, other), no linkage to `Fault`, no expense history UI |
| 10 | Machine-wise revenue | BACKEND ONLY / PARTIAL | `ledger/owner_report.py` (`report`, `owner`) | Only `today`/`week`/`season` periods; no month/custom range, no outstanding receivables per machine, no machine details Revenue tab |
| 11 | Machine-wise operating costs | BACKEND ONLY / PARTIAL | `ledger/owner_report.py` (`report`, `owner`) | Missing repair expenses, margin %, custom date range, and per-machine Financial Performance UI |

## Detailed Findings

### 1. Engine-Hour Tracking (`PARTIAL`)
- **Existing:** `Machine.meter` (Decimal 16,6), `Job.initial`, `Job.final`, `Job.idle`. Updates occur atomically in `field/services.py` (`finish_visit`), `desk/completions.py` (`submit_completion`), and `field/fleet.py` (`report` on interrupted job).
- **Missing Backend:** `MeterLog` audit table recording delta, source (`job`/`service`/`manual`/`fault`), actor, and reason; authorized manual correction command (`O`/`D`/`M`); `last_meter_at` timestamp; explicit powered vs attachment flag.
- **Missing Frontend:** Engine-hours tab on machine detail showing cumulative, productive, downtime, last reading timestamp, hours remaining to service, and history table.

### 2. Machine-Wise Job History (`PARTIAL`)
- **Existing:** `Job` FK to `Machine` and optional `attachment` (`Resource`). `Slot` records historical assignments.
- **Missing:** Unified machine job-history projection combining completed, running, pending-confirmation, interrupted, and upcoming reserved jobs with linked `Charge` amounts (without double-counting attachments), plus searchable/filterable UI tab.

### 3. Fuel Entry and Fuel History (`PARTIAL`)
- **Existing:** `Fill` model (`job`, `machine`, `litres`, `cost`) and operator endpoint `POST /jobs/<id>/fuel/`.
- **Missing:** Optional `job` on `Fill` for staff non-job refills, `operator`/`recorded_by`, `unit_price`, `fueled_at`, `meter_reading`, `notes`; staff fuel entry command; Fleet-level fuel logs and per-machine fuel tab with totals & average price/litre.

### 4. Preventive Maintenance Scheduling (`PARTIAL`)
- **Existing:** `Machine.interval`, `Machine.due`, `Service(machine, reading, cost, mechanic)`, `POST /machines/<id>/service/`.
- **Missing:** `MaintenanceOrder` model (`scheduled|in_progress|completed|cancelled`), configurable `interval` & `approaching_threshold`, `last_service_meter` & `last_service_at`, maintenance window blocking, mechanic assignment, and UI lifecycle actions.

### 5. Maintenance Alerts (`PARTIAL`)
- **Existing:** Inline `overdue` and `approaching` (hardcoded `<= 10`) in `field/fleet.py`.
- **Missing:** Deduplicated `MaintenanceAlert` records recalculated on meter update, interval change, service completion, schedule change, and fault open/repair; clickable links with non-color severity indicators.

### 6. Affected Booking Rescheduling (`PARTIAL`)
- **Existing:** `desk/booking.py` `disrupt(resource)` atomically releases active/future booking slots, preserves queue creation order, transitions requests to `queued`, and enqueues `change` notices.
- **Missing:** Read projection & UI showing affected bookings, original schedule, queue priority, rescheduling reason, compatible available alternative machines, and direct reassignment link/action to the Dispatch Board.

### 7. Spare Parts Inventory (`PARTIAL`)
- **Existing:** `Part(sku, label, minimum)` and `Movement(part, delta, reason, service)` with atomic non-negative balance check in `field/maintenance.py` `move_part()`.
- **Missing:** `Part` metadata (`description`, `category`, `compatible_types`, `unit`, `unit_cost`, `active`), `Movement` snapshot fields (`unit_cost`, `recorded_by`, `fault`), `add/update part` endpoints, dedicated part detail view with stock movement history & valuation.

### 8. Low-Stock Alerts (`BROKEN / PARTIAL`)
- **Existing:** `Fleet.tsx` marks `part.balance < part.minimum` as `Reorder`.
- **Bug:** Threshold rule requires **Out of stock** when `balance == 0` and **Low stock** when `0 < balance <= minimum`.
- **Missing:** Persistent status badges, summary counts (`In stock`, `Low stock`, `Out of stock`), and status filtering.

### 9. Repair Expense Tracking (`PARTIAL`)
- **Existing:** `Service.cost` (Decimal 16,2).
- **Missing:** Itemized `RepairExpense` model linked to `Machine` and optional `Service`/`Fault` with `parts_cost`, `labour_cost`, `external_cost`, `other_cost`, `total_cost`, `expense_date`, `recorded_by`, `notes`, `receipt_ref`; duplicate-safe aggregation into machine operating costs.

### 10. Machine-Wise Revenue (`BACKEND ONLY / PARTIAL`)
- **Existing:** `ledger/owner_report.py` computes `billed` (`Charge.amount`) and `receipts` (`Receipt.amount`) per machine using decimal arithmetic and attributes job charges to `Charge.machine` (avoiding tractor+attachment duplication).
- **Missing:** `month` and `custom` (`from`/`to`) date-range filters, `outstanding` (`billed - receipts`), future expected booking revenue separated from earned revenue, billable job count, and machine detail Revenue UI.

### 11. Machine-Wise Operating Costs (`BACKEND ONLY / PARTIAL`)
- **Existing:** `ledger/owner_report.py` computes `fuel`, `service`, `wages`, and `contribution = billed - fuel - service - wages`.
- **Missing:** Integrating itemized `RepairExpense` without double-counting `Service.cost` or parts consumption, contribution margin %, and per-machine Financial Performance UI + Fleet overview comparison table.

## Architecture & Safety Constraints Reused
- All write commands go through `shared.commands.execute` under `Gate(pk=1)` with UUID `Idempotency-Key`.
- Existing RBAC roles reused: `O` (Owner), `D` (Dispatcher), `F` (Operator), `M` (Mechanic), `Farmer` (blocked from all internal fleet/expense/inventory endpoints).
- Existing `field`, `desk`, and `ledger` models remain source of truth; no duplicate ledgers introduced.
- Minimal neutral ERP styling integrated cleanly into the existing `staff_workspace.html` / `styles.css` design language alongside existing React views.
