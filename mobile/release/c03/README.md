# C03 · Assigned Work

The operator shell loads the documented /api/work/ projection for the selected IST date with stable ID order. An empty list, an unavailable service and a stale assignment are separate outcomes. Running work takes precedence. The date and page are safe to reload. Readings and retry tokens are kept only in the current tab.

B02/B04 must supply authenticated, operator-scoped reads, object checks on start, observed machine meter, version and gate-protected replay. The client posts decimal strings with CSRF and one UUID per intent. After an Ack it reloads Work for authoritative state. A lost response can only be retried unchanged in the current view. After leaving the screen, check job and audit records with dispatch before starting again.

Run the [C02 browser checks](../c02/README.md) including mobile/tests/c03.cjs. The browser runs the actual Django login and HTML against a temporary database with synthetic users. Intercepted Work and start responses exercise the UI only. Confirm two separate operator sessions, concurrent start, reassign-before-start and replay after a dropped response against B04 before release. No demo assignment is included in the runtime.
