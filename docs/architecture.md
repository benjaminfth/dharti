# One deployment, three feature owners

A Django modular monolith with vertical slices and a single PostgreSQL database. React desktop consumes REST reads and the operator PWA uses scoped templates. Server views read query services. Thin POST views validate forms and call transactional commands. Keep calculations pure. Use explicit synchronous orchestration in shared/flows.py, no circular model imports, network calls or invisible signal chains inside commits.

## 1 · Context

```mermaid
flowchart TD
  Farmer -->|Call or voice note| Dispatcher
  Dispatcher --> ERP[Dharti]
  Operator -->|Phone evidence| ERP
  Mechanic --> ERP
  Owner --> ERP
  ERP -->|Hindi| WA[Twilio Sandbox]
  WA --> Farmer
  ERP -->|Test orders| RP[Razorpay]
```

## 2 · Request architecture

```mermaid
flowchart TD
  Browser --> Session[Session and CSRF]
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
  Shell --> Desk
  Shell --> Field
  Shell --> Ledger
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
  Request --> Public{Login or probe?}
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
  participant M as WhatsApp adapter (Developer 3)
  participant W as WhatsApp
  D->>A: Reserve bundle and version
  A->>P: Lock gate and check rank, slots, leave
  alt Any conflict
    P-->>A: Roll back
    A-->>D: 409 and reason
  else Free
    A->>P: Commit slots, notice and event
    D->>M: Send pending message
    M->>A: Claim eligible notice and commit
    M->>W: Send approved demo contact
    W-->>M: SID
    M->>A: Record provider outcome
    A->>P: Save SID and refresh status
  end
```

```mermaid
sequenceDiagram
  participant O as Operator
  participant X as Flow
  participant B as Field
  participant C as Ledger
  participant A as Desk
  O->>X: Photo, readings and farmer assent
  X->>B: Lock and sign visit
  X->>C: Post hire and accrue wage
  X->>A: Complete and enqueue reaper if combine
  X-->>O: Commit all or roll back all
```

```mermaid
sequenceDiagram
  participant User
  participant C as Collections
  participant R as Razorpay Test
  User->>C: Request partial amount
  C->>C: Lock and reserve balance
  C->>R: Create order in paise
  R-->>C: Order ID
  C-->>User: Reload checkout options
  User->>R: Test checkout
  R-->>User: Signed response
  User->>C: Submit response
  C->>R: Verify signature locally then fetch payment
  R-->>C: Status, order, amount and currency
  C->>C: Recheck under lock, post once if captured
  C-->>User: Receipt or pending review
```

```mermaid
sequenceDiagram
  participant B as Fleet
  participant X as Flow
  participant A as Dispatch
  participant C as Ledger
  B->>X: Report breakdown
  X->>B: Close segment and quarantine
  X->>C: Accrue interrupted wage if applicable
  X->>A: Release bundles and queue notices
  A-->>B: Affected count after commit
```

## 9–10 · Data and ownership

```mermaid
flowchart TD
  Contact --> Plot --> Queue --> Reservation
  Reservation --> Visit --> Evidence --> Charge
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
