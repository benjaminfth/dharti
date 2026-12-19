# Dharti Agri Rentals · 24-hour build plan

Approved design — Django modular monolith, PostgreSQL, React desktop with same-origin REST, and an online operator PWA. The local scaffold runs Django and PostgreSQL. Product routes, screens, business tables and provider integrations are pending.

## Local setup

Start Docker Desktop with Linux containers and run these commands from the repository root. Python 3 generates the local secrets once. Keep the ignored `.env` with its matching database volume. Compose builds the database URL from the generated hex password and uses a private database network. The bundled PostgreSQL account has test database creation privileges and is for local development only.

```sh
python ops/init_env.py
docker compose -p dharti-a00 up -d --build --wait
docker compose -p dharti-a00 exec web python manage.py migrate --noinput
docker compose -p dharti-a00 exec web python manage.py check --database default
docker compose -p dharti-a00 exec web python manage.py makemigrations --check --dry-run
docker compose -p dharti-a00 exec web python manage.py test
```

Gunicorn listens on the host at `127.0.0.1:8000`. Open [/login/](http://127.0.0.1:8000/login/) for staff sign-in. The /health/ probe requires the desk gate migration. The root URL is unused. Use the checks above to verify setup. Rebuild after source changes. Stop with `docker compose -p dharti-a00 stop` to keep the data. Use a distinct project name for each checkout and run only one stack on port 8000 at a time.

See [Reading order](#reading-order) below for deployment steps and each developer?s tickets.

The most valuable proof is one farmer’s story. Recover a missed call, reserve scarce resources fairly, show the real phone confirmation, record four meter hours with one stuck hour, and explain a ₹3,000 bill and ₹1,500 remaining balance. Tool and harvest side cases stay in the backlog. The standalone original brief is absent here. Check the six-scene requirements transcription against it before approval.

[Operator architecture](planning/docs/mobile-architecture.md) · [Screens](planning/docs/mobile-screen-inventory.md) · [Shared API and recovery](planning/docs/mobile-integration.md) · [Installation](planning/docs/mobile-deployment.md)

## Developer workspaces

Keep shared plans in [planning/](planning/). Each developer works in a separate checkout on a ticket branch. Follow the [worktree guide](planning/docs/git-strategy.md) and [ownership rules](planning/docs/developer-ownership.md).

- **A** owns the shared runtime, React foundation and `desk/` except WhatsApp.
- **B** owns `field/`, `ledger/` and integration tests.
- **C** owns `mobile/` and `desk/whatsapp/`.

## Reading order

1. [Requirements and acceptance](planning/docs/requirements.md) · [Scope and estimates](planning/docs/scope.md) · [Decisions and alternatives](planning/docs/architecture-decisions.md)
2. [System diagrams and security](planning/docs/architecture.md) · [Domain policy](planning/docs/domain-model.md) · [Database](planning/docs/database-schema.md) · [API guide](planning/docs/api-contracts.md) · [OpenAPI](planning/docs/openapi.yaml)
3. [Page map](planning/docs/ui-ux.md) · [Owners](planning/docs/developer-ownership.md) · [Dependencies](planning/docs/dependency-map.md) · [Roadmap](planning/docs/24-hour-roadmap.md) · [Git and repository](planning/docs/git-strategy.md)
4. [Tests and fixtures](planning/docs/testing-strategy.md) · [Deployment and integrations](planning/docs/deployment.md) · [Risk register](planning/docs/risk-register.md) · [Demo and judge questions](planning/docs/demo-plan.md)

| Developer | Responsibility | Start |
|---|---|---|
| 1 | Desk, shared runtime and React foundation | [Prompts](planning/prompts/developer-1.md) · [Tickets](planning/tasks/developer-1.md) |
| 2 | Field, ledger and Razorpay Test | [Prompts](planning/prompts/developer-2.md) · [Tickets](planning/tasks/developer-2.md) |
| 3 | Operator PWA and WhatsApp integration | [Prompts](planning/prompts/developer-3.md) · [Tickets](planning/tasks/developer-3.md) |

Start A01, B01 and C01 together. B15 covers payment readiness. Confirm contracts before dependent code. Developer 3 owns the WhatsApp integration. Developer 1 persists booking notices atomically. Provider actions and deployment require separate human authorization.
