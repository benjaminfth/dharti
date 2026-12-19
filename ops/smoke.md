# A01–A03 local verification

Run the [local setup](../README.md#local-setup) on a separate Compose project and a fresh volume. Install `openapi-spec-validator` and `openapi-schema-validator` in a development virtual environment for the first check. The Docker image only needs the runtime requirements.

```sh
python planning/docs/check_contract.py
docker compose -p dharti-a00 up -d --build --wait
docker compose -p dharti-a00 exec -T web python manage.py check --database default
docker compose -p dharti-a00 exec -T web python manage.py makemigrations --check --dry-run
docker compose -p dharti-a00 exec -T web python manage.py migrate --noinput
docker compose -p dharti-a00 exec -T web python manage.py migrate --check
docker compose -p dharti-a00 exec -T web python manage.py test
python ops/seed_local.py
python ops/seed_local.py
curl --fail http://127.0.0.1:8000/health/
git diff --check
```

## Observed on 19 December 2026

- A01 validated 53 OpenAPI paths, desktop permissions and filters, examples and negative cases. The ten JSON reads are contracts for later screens.
- A02 and A03 passed 11 tests on PostgreSQL including a fresh test database, a forced rollback and two simultaneous identical commands. The latter produced one effect and one event. A stale version, changed payload and hidden target were rejected.
- The host migration generator could not connect to container-only PostgreSQL. The container checks passed with no migration drift. B can depend on `desk.0003_desk_records`.
- The first live seed created the monsoon dataset for 20 December. The second reported it was already applied. The automated test compared ordered snapshots before and after replay and checked that a subsequent change survives reseeding.
- The live probe returned 200 with ok true. An HTTP client fetched /login/, submitted the masked token with the named credentials, followed the redirect and posted /logout/ with the new token. Operator, dispatcher, mechanic and owner reached Work, Board, Fleet and Overview respectively. Missing CSRF returned 403. Non-owners received 403 on Overview. Protected pages returned 401 after logout.

## Remaining checks

The landing pages are placeholders. A browser connection was unavailable for visual verification. Check layout, focus and Back navigation in a browser before release. Real-device operator journeys, HTTPS, B/C integration and code review remain open. No booking, pricing, payment or provider actions were exercised.
