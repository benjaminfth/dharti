# One deployment, two server owners and one mobile owner

A Django modular monolith with vertical slices and a single PostgreSQL database. Templates read query services. Thin POST views validate forms and call transactional commands for writes or the pure pricing service for previews. Keep calculations pure. Use explicit synchronous orchestration in shared/flows.py, no circular model imports, network calls or invisible signal chains inside commits.

[Design atlas with 14 editable SVG and Mermaid pairs](diagrams/README.md) · [Unified system](diagrams/unified-system-architecture.svg) · [Phone internals](mobile-architecture.md) · [Shared integration](mobile-integration.md)

The desktop and operator PWA are two presentations of the same ERP. Server-rendered GETs and same-origin commands use one access policy. Stateful login is deliberate. Each operation supplies its target and inputs without depending on navigation history. A quote is read-only. Atomic finish recalculates against stored facts. Provider calls stay outside the lock. Neither browser connects to storage.

## 1 · Context

```mermaid
flowchart TD
  Farmer -->|Call or voice note| Dispatcher
  Dispatcher --> ERP[Dharti]
  Operator -->|Work and Cash| PWA[Operator PWA · C]
  PWA --> ERP
  Farmer -->|Reviews quote and assents| PWA
  Mechanic --> ERP
  Owner --> ERP
  ERP -->|Hindi| WA[Twilio Sandbox]
  WA --> Farmer
  ERP -->|Test orders| RP[Razorpay]
```

## 2 · Request architecture

```mermaid
flowchart TD
  Web[ERP browser] --> Session[Session and CSRF]
  PWA[Online operator PWA] --> Session
  Session --> Views[Role scoped views]
  Views --> Queries
  Views --> Commands[Validated commands]
  Commands --> Rules[Domain rules and audit]
  Rules --> ORM
  Queries --> ORM
  ORM --> DB[(PostgreSQL)]
  Commands -->|After commit| Adapters[External delivery and payment]
```

## 3 · Application modules

```mermaid
flowchart TD
  Web[A and B desktop] --> Desk[A desk]
  Web --> Field[B field]
  Web --> Ledger[B ledger]
  Phone[C mobile templates and client] --> Auth[A session and CSRF]
  Phone --> Field
  Phone --> Ledger
  Desk --> Intake[Registry and intake]
  Desk --> Booking[Queue and bundles]
  Desk --> Notices
  Field --> Visits[Evidence and diesel]
  Field --> Fleet[Tools and maintenance]
  Ledger --> Bills[Charges and collections]
  Ledger --> Insights[Wages and reports]
```

## 4–7 · Boundaries and infrastructure

See [dependency map](dependency-map.md) for module edges, [ER diagram](database-schema.md) and [deployment topology](deployment.md).

```mermaid
flowchart TD
  Request[Desk or phone request] --> Public{Login or probe?}
  Public -->|Yes| Limited[Restricted public handler]
  Public -->|No| Signed{Valid session?}
  Signed -->|No| Unauthorized[401]
  Signed -->|Yes| Check{Role and CSRF if POST?}
  Check -->|No| Forbidden[403]
  Check -->|Yes| Scope{Object in scope?}
  Scope -->|No| Hidden[404]
  Scope -->|Yes| Run[Read or transactional action]
```

## 8 · Critical sequences

```mermaid
sequenceDiagram
  participant D as Dispatcher
  participant A as Desk
  participant P as PostgreSQL
  participant W as WhatsApp
  D->>A: Reserve bundle and version
  A->>P: Lock gate and check rank, slots, leave
  alt Any conflict
    P-->>A: Roll back
    A-->>D: 409 and reason
  else Free
    A->>P: Commit slots, notice and event
    D->>A: Send pending message
    A->>W: Send approved demo contact
    W-->>A: SID
    A->>P: Save SID and refresh status
  end
```

```mermaid
sequenceDiagram
  participant O as Operator
  participant X as Flow
  participant B as Field
  participant L as Ledger
  participant A as Desk
  O->>X: Proposed readings for own running job
  X->>L: Quote from validated inputs and stored rate
  L-->>X: Decimal estimate
  X-->>O: Display before farmer assent
  O->>X: Photo, readings and farmer assent
  X->>B: Lock and sign visit
  X->>L: Post hire and accrue wage
  X->>A: Complete booking and optionally enqueue P1 reaper
  X-->>O: Commit all or roll back all
```

```mermaid
sequenceDiagram
  participant User
  participant L as Collections
  participant R as Razorpay Test
  User->>L: Request partial amount
  L->>L: Lock and reserve balance
  L->>R: Create order in paise
  R-->>L: Order ID
  L-->>User: Reload checkout options
  User->>R: Test checkout
  R-->>User: Signed response
  User->>L: Submit response
  L->>R: Verify signature locally then fetch payment
  R-->>L: Status, order, amount and currency
  L->>L: Recheck under lock, post once if captured
  L-->>User: Receipt or pending review
```

```mermaid
sequenceDiagram
  participant B as Fleet
  participant X as Flow
  participant A as Dispatch
  participant L as Ledger
  B->>X: Report breakdown
  X->>B: Close segment and quarantine
  X->>L: Accrue interrupted wage if applicable
  X->>A: Release bundles and queue notices
  A-->>B: Affected count after commit
```

## 9–10 · Data and ownership

```mermaid
flowchart TD
  Contact --> Plot --> Queue --> Reservation
  Reservation --> Visit[Phone visit] --> Evidence --> Charge
  Visit --> Preview[Read-only estimate]
  Reservation --> Custody --> Return --> Charge
  Charge --> Statement
  Payment --> Statement
  Statement --> Dues --> Reminder
  Charge --> Contribution
  Costs --> Contribution
```

[Developer ownership diagram](developer-ownership.md) identifies shared-file boundaries.

## Security and operations

Use named Django accounts, framework password hashing and validators, CSRF, same-origin cookies with HttpOnly session, SameSite Lax, Secure over HTTPS, explicit allowed hosts, login throttling at ingress, short session life and logout between roles. No public registration. Query by authorised scope, validate allowlisted fields and enums, use ORM parameter binding and escaped templates. Neutralise formula-leading untrusted CSV cells. Keep private photos inside DB, decode JPEG/PNG, reject above 5 MiB or 12 MP, re-encode stripped of location metadata. Only assigned operator during work and authorised review staff see evidence. Never use a public media URL.

Return safe typed errors. Log request ID, actor ID, action, elapsed time, outcome and record ID to stdout. Keep secrets, message text, signatures, phones and photos out of logs. Provider acceptance is distinct from delivery. Configuration from environment, separate demo DB and test keys. Use synthetic data except consented test phone. Production needs retention rules, consent management, backups with restore drills, fine-grained permissions, reconciliation workers, monitoring, stronger login controls and tenant redesign if shared.

References for implementers include [Django security](https://docs.djangoproject.com/en/5.2/topics/security/), [deployment checks](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/) and [PostgreSQL locks](https://www.postgresql.org/docs/current/explicit-locking.html).
