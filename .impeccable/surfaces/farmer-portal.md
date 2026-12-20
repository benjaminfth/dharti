# Farmer portal

Mode: Operate. A farmer uses the portal to request machinery, track bookings and jobs, manage fields, and understand bills and payments. Most use is by phone; the desktop view should support efficient record review.

## Direction contract

**THESIS** Treat farmer self service as a compact rental register: every booking, field, job and bill is a legible record with a predictable detail path.

**OWN-WORLD** Inherit Dharti’s mint rail, deep green selection, white work surface, cool grey canvas, compact system typography and amber attention state. Use square table rows, restrained corners and tabular values.

**STORY** Find a record in one row, inspect its full detail, then take only an action the current workflow permits. Booking updates are available before dispatch; cancellation is submitted to staff as a tracked issue. Payment rows show amount, receipts and remaining due.

**FIRST VIEWPORT** Main work area occupies the left; a fixed navigation rail sits at the left on desktop with account and install controls. The page title, concise status totals, filters and a single-row-per-record table lead. Selecting a booking opens a detail page with field, service, window, status, rate and allowed actions. On narrow screens navigation becomes a compact top section and tables become horizontally scrollable or row summaries.

**FORM** seed: none (pinned). “Sidebar fixed at the right side” and “single row per booking with overview details and when I click on it it should show a form like details with option to edit, update or cancel request.”

**FINISH** Tables keep a compact header, aligned currency and a readable empty state. Detail screens expose only permitted actions; booking changes submit a tracked request where direct edit is closed. Preserve keyboard focus, Hindi labels, CSRF-protected forms and minimum 40px touch targets. Mobile tables scroll within their own panel and never shrink numeric columns into unreadable text. No screenshots/assets are added by this change.
