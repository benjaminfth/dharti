# C06 · Operator cash

Only the operator shell renders the simulated cash controls. Load /api/collections/ by page and stable ID order. B20 must filter by authenticated charge.job.operator **before** pagination and recheck ownership, amount, outstanding due and fixed cash method under the gate. The client cannot derive ownership from the projection. It ignores null-job and zero-due lines and renders no farmer directory, UPI or checkout controls.

Review amount and charge before POST /charges/{id}/pay/. The server accepts a two-decimal INR string, cash method, CSRF and an idempotency key. It must return the receipt ID as Ack.id and post once per replay key. The UI refreshes the list and never calculates a balance. A failed refresh after a receipt does not repeat payment.

Unconfirmed entries freeze new payments in the live tab. Consult dispatch and check the balance. The operator can deliberately review and retry only the identical intent with the original key. Refresh does not resend. A conflict blocks retry. When the tab or key is lost, compare job and receipt records with dispatch before any new entry. No browser persistence or offline queue.

## Checks for C05 and C06

Use the [C02 browser setup](../c02/README.md) with C02_BROWSER=1, CHROME_PATH and NODE_PATH. The Chrome tests run against local Django sessions with synthetic accounts and intercepted B endpoints.

```sh
python planning/docs/check_contract.py
python manage.py check
python manage.py makemigrations --dry-run --check
python manage.py test mobile.tests.test_c02 shared desk
git diff --check
```

The test fixture starts with ₹3,000.00 due and returns ₹2,000.00 after ₹1,000.00. Verify the same scenario with B20, including a different operator, concurrent posting, refreshed desk balance and duplicate receipt prevention. C10 must still verify physical devices. No live money or deployment.
