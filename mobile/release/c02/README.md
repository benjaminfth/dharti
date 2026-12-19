# C02 · Operator shell and session handoff

Use /login/ with a named staff account. The existing Django session determines the landing. Operators see /work/ and /collections/ with Work and Cash navigation. Dispatchers, owners and mechanics retain their shared landings. An operator shell contains no C01 data. Live Work content belongs to C03 and collections to C06.

The shared login and operator logout forms support native POST with a masked CSRF token. With JavaScript they send the CSRF header, disable duplicate submissions, follow same-origin redirects and clear the password field. No account data or drafts are persisted in browser storage by the shell. On expiry, returning to a hidden tab or restoring history, the browser rechecks the server before displaying private content. A failed network sign-out requires a deliberate retry.

## Review with A and B

- A reviews template discovery, the Docker copy rules, shared login, and role checks on the existing Work and planned Collections routes. The two routes return HTML recovery pages for browser access errors and retain JSON errors for API clients.
- B provides operator-scoped server data before enabling assignments or balances. Keep the role check, scoped queries and session lifetime when replacing the setup panels. Review visibility changes before C04 opens the camera so switching to a picker does not discard unsaved inputs.
- C10 still requires a real shared handset, back/forward navigation, rotation, zoom, cookie expiry and HTTPS checks. Headless Chrome is browser evidence only.

## Repeat locally

With the project dependencies, a PostgreSQL test-capable role, Playwright Core available to Node and CHROME_PATH pointing at Chrome, run these commands from the repository root. C02_BROWSER enables one LiveServerTestCase. It seeds only Django's disposable test database through the existing seed_demo command. C02_SCREENSHOT is an optional output path outside the release.

```powershell
$env:C02_BROWSER = '1'
python manage.py check
python manage.py makemigrations --dry-run --check
python planning/docs/check_contract.py
python manage.py test mobile.tests.test_c02 shared desk
```

The browser test exercises wrong passwords, repeated taps, navigation, offline logout, Back after logout, missing cookies, a simulated two-hour timer and wrong-role denial. The normal shared runtime tests cover CSRF rejection and role changes. Do not use real contact details or staff credentials in these tests.
