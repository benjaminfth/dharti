# Fleet workspace

B10 and B11 actions now use the React Fleet workspace at /fleet/. Machines shows configured equipment type names, search, server-side type filtering and pagination. Customize view saves table density and column visibility in the current browser. The fault queue covers all open faults, and History shows the 25 most recent services and stock movements.

Dispatcher, owner and mechanic can view Fleet and report a fault. The form requests interrupted-work readings only when the machine or attachment is on a running visit. Owners and mechanics can record service, close faults and record signed stock movements. Existing server validation and the replay gate remain authoritative. Closing a fault does not restore the old reservations.

The public Fleet API payload and command contracts stay as published. Bootstrap data is server-rendered into the existing desktop shell. Equipment labels are managed in Owner Settings. Machine record creation, interval editing, part creation and minimum edits require separate Field configuration commands. The UI does not write any of those fields.

Verification used an isolated PostgreSQL database and a production build on
port 8110. Compose passed 103 tests, 68 OpenAPI paths, migrations and health
checks. Chrome verified service, fault reporting and repair, insufficient
stock, stock receipt, history, preference persistence and the 360px layout.
The interrupted-work path remains covered by the backend suite.
