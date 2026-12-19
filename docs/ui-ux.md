# Screen map

A owns the desktop shell and tokens. B owns desktop field and finance pages. C owns all mobile UX including sign-in, Work and Cash. The table describes desktop pages unless marked operator. Top bar shows Dharti, local business date, role, TEST MONEY banner and logout. Desktop sidebar follows the workday. Operator phone uses Work and Cash with logout in the header. See [screen inventory](mobile-screen-inventory.md). Dispatcher lands on board, operator on Work, mechanic on Fleet when enabled and owner on Bills with village totals until Overview is delivered. Hide unavailable navigation and enforce the same permissions on the server.

| Owner and route | Main content and primary action |
|---|---|
| A /login/ | Named login, generic error, resume allowed destination |
| A /desk/ | Callback count, phone/name search, village, unresolved leads, group count. Save phone immediately then complete inline farmer, plot and request forms |
| A /board/ | Day and asset filters, free time grid with travel hatching and leave, ranked queue with skip reasons, reserve/move/hold dialog |
| A /messages/ | Pending, failed, uncertain and delivered notices. Masked contact, Hindi preview, send and refresh |
| B /work/ | Desktop dispatcher and owner read-only visit status. Operator rendering belongs to C |
| B /tools/ | Tagged asset search, borrower, overdue filter, conditions, deposit, separate late bill and refund preview |
| B /fleet/ | Fault count and affected bookings first, service due by hours, parts below minimum, repair and movement forms |
| B /bills/ | Village and farmer search, open amount and statement link |
| B /farmers/{id}/bill/ | Print-friendly job rows, actual units, credits, receipt references, outstanding balance and due dates |
| B /collections/ | Scoped charge list, cash or UPI form, test checkout, pending verification and reminders |
| B /owner/ | Today/week/season switch, billed versus collected, running costs, contribution, idle bars, village dues, wages, EMI, claims and export |
| B /export/ | Download only, same period and totals as overview |

Use local system fonts with Devanagari fallback, 16px body, 24px headings, 4/8/12/16/24 spacing, 8px radius. Ink #142D25, canvas #F6F8F4, action #155C43, warning #824500, danger #A12323, white panels. Pair text with icons. Reuse button, field with unit, status badge, receipt summary, alert, confirmation panel and sortable paginated table. Use visible focus, explicit labels, 44px controls and tab order. Right-align tabular INR. Never rely on colour alone.

At 360px stack controls, collapse schedule into asset cards with next free interval, retain totals above fold and pin a single primary action. Empty lists explain next action. During submit disable double tap and show progress. Preserve inputs on 422, reload conflicts with a reason on 409, mark uncertain operations for review on lost connection. Never show success before acknowledgement. Print hides navigation and retains test label.
