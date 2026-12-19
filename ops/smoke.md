# Local Compose verification

Follow the [local setup](../README.md#local-setup) with a separate project and port for a fresh database. The verification image contains the OpenAPI validators. The web image only needs runtime dependencies.

```sh
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps -a
docker compose logs verify
curl --fail http://127.0.0.1:8000/health/
git diff --check
```

The [verification script](verify.py) runs checks sequentially and returns the first failing command's exit code. A new web container waits for that script. An already running web container can continue serving its previous build. Stop the stack before startup if you need to exclude concurrent traffic. Avoid running two test commands against the same project.

On failure, inspect the verification logs before retrying. Fix model drift in the owning app with a reviewed migration. A missing gate after migration requires database investigation. Startup never creates migrations, resets data or repairs a missing gate by hand. A failed check after migration does not undo migrations already committed.

## Observed on 19 December 2026

- The default Compose project retained its database and passed verification. In an isolated project with a temporary PostgreSQL data directory, masking the contract checker caused verification to exit 2 and left web in Created state. Restoring the checker allowed fresh migrations, gate lookup and optional seeding to complete. The health probe succeeded. Repeating startup reported the seed already applied.
- A01 validated 53 OpenAPI paths, desktop permissions and filters, examples and negative cases. The ten JSON reads are contracts for later screens.
- A02 and A03 passed 11 tests on PostgreSQL including a fresh test database, a forced rollback and two simultaneous identical commands. The latter produced one effect and one event. A stale version, changed payload and hidden target were rejected.
- The host migration generator could not connect to container-only PostgreSQL. The container checks passed with no migration drift. B can depend on `desk.0003_desk_records`.
- The first live seed created the monsoon dataset for 20 December. The second reported it was already applied. The automated test compared ordered snapshots before and after replay and checked that a subsequent change survives reseeding.
- The live probe returned 200 with ok true. An HTTP client fetched /login/, submitted the masked token with the named credentials, followed the redirect and posted /logout/ with the new token. Operator, dispatcher, mechanic and owner reached Work, Board, Fleet and Overview respectively. Missing CSRF returned 403. Non-owners received 403 on Overview. Protected pages returned 401 after logout.

## A14 dashboard verification

- `npm --prefix frontend run build` passed TypeScript and Vite compilation. The production build emitted two Lucide module directive warnings. The icons rendered correctly in Chrome.
- `docker compose up -d --build --wait` passed the 53-path contract check, all 15 Django tests on PostgreSQL, migration checks and the health probe. The new cases cover D/O access, hidden pages for operators, expired sessions, invalid filters, pagination, day boundaries and released slots.
- In headless Chrome at 360, 390, 768, 900, 1100, 1280 and 1440 CSS pixels the seeded board had no horizontal overflow. The first mobile request was inside the viewport and expanded on tap. A simulated failed read recovered on Retry. Clearing the session cookie and requesting another page returned the user to login.
- To reproduce, sign in as dispatcher and choose 20 December 2026 on the original local seed, or your own seed date. Search for Ram, expand request 41, exercise a missing name, clear filters, filter tools and change page. Expand Operators and confirm two absences. Check Callbacks, All requests, Resources and an empty day. Sign out, switch to owner, compare the five service counts and open dispatch. Use the browser network panel to block one board read and unblock before retrying.

## Remaining checks

Operator and mechanic landing pages remain placeholders. The dashboard is read-only. Real-device journeys, HTTPS, B/C integration, history restoration across browsers and team review remain open. No booking, pricing, payment or provider actions were exercised.

## Private recovery rehearsal

Use the local Compose monsoon demo seeded via `ops/seed_local.py` with its matching ignored `.env.demo`. Pause writes. Run `python ops/rehearse.py` from the repository root. The script reads a custom-format PostgreSQL dump into memory, creates a new randomly named database in the private Compose cluster, restores it in one transaction and compares every public table count. It never replaces an existing database. The copy remains private on the same volume for inspection. This checks restoration and does not provide an off-host backup.

The smoke script confirms the restored database name, blocks outbound Python socket connections and DNS lookups during local Django login checks, and rolls back session changes. Timings include the login page, CSRF form POST and role landing using Django's test client. The PostgreSQL connection stays local. The host network stays enabled.

On 2026-12-19 the rehearsal matched 22 tables and 81 requests. Dispatcher took 190 ms, owner 143 ms, operator 133 ms and mechanic 131 ms. On that copy only, Chrome tested missed call capture, farmer creation, bigha conversion, queueing, reservation, rejected move, successful move and cancellation. Check 360px and 1440px widths. The copy diverges from the source after browser writes. No live delivery, payment, external hosting, HTTPS device test or actual WAN outage was exercised.
