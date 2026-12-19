# C04 · Running job and farmer review

The operator Work page mounts the card for an active job independently of date and pagination. If B has not supplied the job it remains unavailable. No assignment ID is treated as a job ID. The browser tests inject a synthetic context and intercept the missing endpoints only in Playwright.

### Handoff to A and B

- Confirm the internal Django template context with B. Render mobile/shell.html with the authenticated operator's optional active_job dictionary, for example {"job":7,"request":41,"initial":"100.000000","code":"T01","village":"Simrol"}. The numeric job, numeric request and initial decimal string are required here. No change to the public Work JSON is assumed. Never accept this context from query parameters.
- After B04 starts a job the client reloads the day. Return the scoped active job and exclude it from duplicate page items. The existing shared landing currently supplies only title and session lifetime. Until B02, B04 and B13 are wired, live starting and quoting cannot be verified.
- B13 must check running ownership and validate measurements. POST /jobs/7/quote/ sends only final, idle and acres as decimal strings, with CSRF and no replay key. Honor WorkQuote and typed validation or closed-job responses. No browser pricing or client-provided totals.
- The image and accepted estimate are held in memory only. C05 must submit the exact original file and agreed values with a stable multipart replay key. B05 must validate decoded size, re-encode to strip metadata, protect private storage and recompute the charge. No submission, signature storage, bill or upload occurs in C04.

### Verification

Use the [C02 setup](../c02/README.md). With C02_BROWSER=1, the same live test runner now executes C02, C03 and C04 in sequence.

```sh
python planning/docs/check_contract.py
python manage.py check
python manage.py makemigrations --dry-run --check
python manage.py test mobile.tests.test_c02 shared desk
git diff --check
```

At 360 CSS px check the start meter, idle exclusion, acres, photo replacement, quote and confirmation. Edit the readings and verify assent disappears. The browser checks cover corrupt, disguised and oversized files, interrupted and stale requests, mismatched job, field errors and closed state. Browser file inputs simulate photo selection. Real camera permissions, actual handset resume, live pricing, assignment isolation and PostgreSQL start replay must still be verified with the backend owners.
