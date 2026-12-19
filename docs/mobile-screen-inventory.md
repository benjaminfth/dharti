# Operator screens and journeys

Arjun needs to finish work in sunlight with one hand. Ram needs a legible explanation before consenting. Use the [shared tokens](ui-ux.md), two labelled bottom links Work and Cash with active state, visible user and logout, one sticky primary action clear of safe areas and keyboard. Use decimal keyboards with unit labels, logical focus, live status announcements, error summary linked to fields, text plus icons and 44 px minimum targets. Reflow at 360 px and 200% zoom. No hover-only controls. Keep farmer review free of other jobs and balances.

| Screen · lead | User and purpose | UI, API and action | Validation and acceptance |
|---|---|---|---|
| Sign in · C | Staff identify themselves | GET/POST /login/?client=operator, named fields and spinner, POST /logout/ | Generic denial on bad credentials. F lands on Work, D board, M fleet when enabled, O Bills with village totals. Logout blocks Back access |
| Work · C | Operator finds next assignment | GET /work/?day=, IST date filter, active card first, machine tag, village, time, status and refresh | Valid date only. Page through own records, no global farmer search. Empty shows “No assignments. Check date or contact dispatch.” New booking appears after refresh |
| Start · C | Operator confirms machine | Inline initial meter and stored version, POST /requests/{id}/start/ | Required reading ≥ current. Stale or reassigned work cannot start. Ack then refresh shows running |
| Record · C | Operator documents work | Final meter, idle hours, acres, file preview and replace, POST /jobs/{id}/quote/ | Apply server measurement errors inline. Invalid file blocks finish. Show uploading state only during upload |
| Review · C | Farmer verifies job on operator device | Large readings, exclusion, quantity, rate and estimate, Edit or affirmative tap then operator submits POST /jobs/{id}/finish/ | Require current quote, photo and fresh assent. Edits reset assent. Disable repeat taps. Ack displays job reference and link to Cash |
| Cash · C | Operator records simulated collection | GET /collections/, own open lines with job IDs, amount, confirmation, POST /charges/{id}/pay/ | Positive INR within due, fixed cash. Show receipt ID and refreshed due. Empty “No open charges”. No checkout script or other borrowers |
| Recovery · C | Operator resolves interruption anywhere | Mobile alert, last confirmed state, Review or Retry and reload scoped GET | Follow [failure matrix](mobile-integration.md). Pending never looks paid. Expired session clears screen |

Work → Start → Record → Review → Cash is the only mobile journey required. Dispatch changes are visible on explicit refresh. No push inbox. Fuel if promoted adds litres and cost to Record before review, each positive and each acknowledged separately via POST /jobs/{id}/fuel/. Verify two fills in a future mobile ticket.
