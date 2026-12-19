# C09 and C10 verification

Release sign-off is pending. The tested application revision is d6ef9824a616a802dbf438bb31d13f43c8aae2ac on c/C10, including C09 bc08f04. Local rehearsal on 19 December 2026 at approximately 16:29 IST used Windows NT 10.0.26300, headless Chrome 159.0.8154.110 and Django on loopback at /work/ with a disposable PostgreSQL test database. No shared host or physical handset was used.

## Browser fallback

The browser opened the versioned public manifest and decoded both PNGs. Chrome parsed the manifest without critical errors. A fresh 360 CSS px touch profile reached sign-in from /work/, signed in to Work and signed out. A separate profile could not see Cash. A new Chrome process with a fresh profile required sign-in again. The run used browser display mode. There is no service worker. A collected-static test checked WhiteNoise manifest and PNG MIME types and dimensions. Session expiry, logout Back, forbidden roles and repeated taps passed the browser checks.

## Contract tests only

* At 360px the synthetic review showed Hindi text, meter 100 to 104, one idle hour and ₹3,000 estimated. The 180px narrow viewport approximates reflow at 200% zoom. Both review actions remained reachable by scrolling. A synthetic JPEG through the Choose file control worked after malformed and oversized file rejection. This does not prove native picker, keyboard or camera behaviour.
* Lost finish responses reused the original file, inputs and replay key. The intercepted endpoint counted one completion. Simulated ₹1,000 cash refreshed ₹3,000 due to ₹2,000. A stubbed message moved from pending to queued to delivered. These results provide no provider or ledger evidence.
* The mobile release directory and browser scripts are outside public static paths. Requests for C01 and C04 fixtures returned 404. Docker's web stage filters Python test sources and the synthetic readiness helper, while verify retains them. Docker was unavailable for an image build.

## Repeat locally

Use the [C02 setup](../c02/README.md) with C02_BROWSER=1, C08_BROWSER=1, CHROME_PATH and NODE_PATH. Install the locked frontend dependencies first. The C10 browser checks run from the C02 suite. Run from the repository root with the local test environment configured.

~~~sh
cd frontend
npm run build
cd ..
python planning/docs/check_contract.py
python manage.py check
python -m pip check
python manage.py makemigrations --dry-run --check
python manage.py collectstatic --noinput
python manage.py test mobile.tests.test_c09 mobile.tests.test_c02 shared desk
git diff --cached --check
~~~

All 51 Django tests passed with the browser flows enabled. All 54 contract paths validated. The frontend build, Django checks, dependency check, static collection and diff checks passed. No migration drift was detected.

## Release gates still open

1. A and B must integrate the scoped assignment, job, bill, notice and cash services. The field and ledger directories on this revision contain only ownership instructions. Verify one real assignment, rejected then accepted evidence, replay under concurrent submissions and cross-operator denial. Record retyped measurements, number of charges and elapsed time from finish acknowledgement to refreshed desk bill.
2. Actual desk balance after ₹500 test capture is **unverified**. No capture was initiated. After explicit authorization, B must verify the test capture and reconcile the same charge in two sessions. Expect ₹1,500 due on phone and desk with exactly two receipts after ₹1,000 cash and ₹500 verified capture on a ₹3,000 bill. Keep actual IDs, timestamps and observed totals private.
3. C must repeat on approved HTTPS with a physical phone. ADB reported zero connected devices. Android Chrome, iOS Safari, installed standalone mode, native camera and file selection, keyboard, real zoom, slow network and LAN outage rehearsal remain unverified. Record device model, OS, browser, approved URL and deployed SHA privately. Use Install app or Add to Home Screen when available, otherwise open /work/ in the browser. Check cold launch, shared-device logout, expiry and re-entry. Never resubmit uncertain work after restart without reconciliation.
4. A must review shared template, static and Docker changes, build the web and verify images and run integration on green main before release. No live WhatsApp, payment or deployment was performed.
