# PostgreSQL contract · freeze at H1

Each logical table has id BIGINT generated primary key and created_at timestamptz default now except the framework user (its own id and date_joined). Use Django app prefixes and standard framework tables for sessions, permissions, groups, joins, content types and migrations. Reference the built-in user using its actual PK type. No custom auth fork.

s varchar(255) unless note, detail, body or condition (text). t timestamptz, d date, i integer, u UUID, b boolean, j jsonb, x private bytea, q numeric(16,6), m numeric(16,2) INR. @ denotes protected FK with index, ? nullable, ! unique, = default. Otherwise required with no default. Index groups separated by spaces, comma joins composite columns. Enforce enum sets from [domain](domain-model.md) and [API](api-contracts.md), positive quantities, nonnegative readings and money, valid dates and paired close fields with checks. Domain services enforce cross-row checks.

| Owner · table | Purpose | Columns | Additional indexes | Invariants |
|---|---|---|---|---|
| A · user | Named staff via Django auth | `username:s!` `password:s` `is_active:b=true` `first_name:s=''` `last_name:s=''` `email:s=''` `is_staff:b=false` `is_superuser:b=false` `last_login:t?` `date_joined:t=now` | username | Standard groups for roles. Operator resources reference a user |
| A · gate | Single write lock | `label:s!` | label | Seed id 1 once |
| A · event | Replay and audit | `actor:@user` `token:u` `digest:s` `action:s` `subject:s` `result:j` | unique(actor,token) subject | No photos, secrets or raw contact info in result |
| A · village | Local units | `district:s` `name:s` `factor:q?` | unique(district,name) | Positive acres per bigha when verified |
| A · farmer | Contact | `name:s` `phone:s` `village:@village` | phone (village,name) | Phone may repeat |
| A · plot | Reusable field | `farmer:@farmer` `village:@village` `label:s` `original:q` `unit:s` `factor:q` `acres:q` | unique(farmer,village,label) | acre or bigha, immutable conversion |
| A · resource | Scheduling identity | `code:s!` `kind:s` `operator:@user?!` `active:b=true` | kind | tractor, rotavator, drill, combine, reaper, tool or operator. Only operator has user |
| A · deal | Group price | `name:s` `village:@village` `service:s` `rate:m` | village | Positive price, one service |
| A · request | Lead and booking | `phone:s` `channel:s` `note:s=''` `farmer:@farmer?` `plot:@plot?` `crop:s?` `service:s?` `tool_type:s?` `desired:t?` `latest:t?` `duration:i?` `travel:i?` `deal:@deal?` `parent:@request?!` `rate:m?` `state:s=lead` `version:i=1` | state,created_at,id farmer,state | Parent only on reaper. Completed intake required to queue except unpriced follow-up |
| A · slot | Resource occupancy | `resource:@resource` `request:@request?` `start:t` `end:t` `reason:s` `released:t?` | resource,start,end request | Null request for leave. Active interval start before end |
| A · notice | Outbox | `request:@request?` `recipient:s` `body:s` `kind:s` `key:s!` `sent:t?` `sender:@user?` `sid:s?!` `state:s=pending` | sent,kind | Recipient staff role or phone. Unique key per trigger |
| B · machine | Mechanical record | `resource:@resource!` `meter:q=0` `due:q?` `interval:q?` `down:b=false` | down | Non-operator only, hours never decrease |
| B · job | Visit | `request:@request` `operator:@user` `machine:@machine` `attachment:@resource?` `start:t` `initial:q` `end:t?` `final:q?` `idle:q=0` `acres:q?` `photo:x?` `assent:t?` `state:s=running` | unique(request) where running request,state | One signed per request for MVP. See interrupted visit rule |
| B · fill | Diesel receipt | `job:@job` `machine:@machine` `litres:q` `cost:m` | machine,created_at | Machine must match job |
| B · loan | Tool custody | `request:@request!` `machine:@machine` `issued:d` `due:d` `out_condition:s` `deposit:m=1000` `returned:d?` `in_condition:s?` `damage:m?` `refund:m?` | unique(machine) where returned null due | Check return after issue, refund plus damage equals deposit on return |
| B · fault | Repair queue | `machine:@machine` `job:@job?` `detail:s` `fixed:t?` `mechanic:@user?` | machine,fixed | Unique open fault per machine |
| B · service | Maintenance | `machine:@machine` `reading:q` `cost:m` `mechanic:@user` | machine,reading | Reading equals current meter |
| B · part | Part catalogue | `sku:s!` `label:s` `minimum:i=0` | sku | Nonnegative minimum |
| B · movement | Parts ledger | `part:@part` `delta:i` `reason:s` `service:@service?` | part,created_at | Nonzero signed units. Issue cost included in service |
| B · attempt | Test checkout | `charge:@charge` `amount:m` `order_id:s?!` `payment_id:s?!` `state:s=creating` `actor:@user` | charge,state | Partial unique(charge) for creating, ready, review. Final states posted or failed. Test INR only |
| B · charge | Immutable hire line | `request:@request` `job:@job?` `loan:@loan?` `machine:@machine` `kind:s` `quantity:q` `rate:m` `amount:m` `village:@village` | unique(request,kind) machine,created_at | Exactly one source. work, base or late |
| B · receipt | Allocated payment | `charge:@charge` `method:s` `amount:m` `reference:s?!` `actor:@user` | charge,created_at | UPI reference required and unique. Positive amount |
| B · credit | Due terms per request | `request:@request!` `due:d` `note:s=''` | due | Set by staff, blank terms mean due on issue |
| B · wage | Operator accrual | `job:@job!` `hours:q` `rate:m` `amount:m` `paid:t?` | paid | One per finished or interrupted segment |
| B · commitment | EMI or subsidy | `machine:@machine` `kind:s` `basis:m` `amount:m` `due:d` `state:s` `ref:s!` | kind,state,due | Unique instalment or claim reference, positive eligible basis for claim |

## Integrity protocol

Use one short transaction per business command at READ COMMITTED. Parse and downsize images before opening it. Lock gate 1 with SELECT FOR UPDATE before any reads that inform writes. Recheck actor, object state, versions, overlaps, custody and balances inside. Verify token plus canonical request digest including target and photo hash. Same actor and token with same digest returns the prior minimal acknowledgement, a different digest conflicts. Insert event in the same transaction. Fail closed if gate missing. No remote I/O while locked. Roll back everything on failure. This serializes writes for a small staff and sacrifices throughput. Test with independent connections. All writers including maintenance and absence must use this path. Disable direct admin edits to operational rows. Production hardening would add range exclusions on active slots and finer locking.

Use a conditional unique constraint on signed job per request, in addition to running uniqueness. Prevent orphaned slot sets by committing whole bundles. Version increments once per request change including recovery. Physical assets use slots and open custody, never an independently decremented available count. Parts on hand = sum of signed movements. Do not delete history. Deactivate resources and users after checking open commitments. Single Dharti business only. No tenant parameter. Changing to SaaS requires redesign of keys and access scope.

Print JOB, BILL line and receipt references using type plus zero-padded immutable PK, gaps allowed. A farmer statement is a dated projection with line IDs, no second posted receivable. Use one consistent read snapshot for aggregate reports. For remote actions commit a local pending acknowledgement before network I/O. A replay reads that acknowledgement without repeating the call. Store terminal provider transitions as separate audited updates. Protect event history from application edits. Restrict backups as they contain photos and phone numbers.

A creates initial desk migration including gate, users via auth dependency. B creates field after desk, then ledger after both. C has no migrations or database access. No reverse FK. Each owner generates only their app migrations after H1. A validates graph and empty DB before integration. Never rewrite applied history. Resolve collision with a coordinated forward migration. See [seeds](testing-strategy.md).

## ER diagram

```mermaid
erDiagram
    %% Mobile assignment follows RESOURCE and SLOT. Preview creates no row.
    USER ||--o{ EVENT : actor
    VILLAGE ||--o{ FARMER : village
    FARMER ||--o{ PLOT : farmer
    VILLAGE ||--o{ PLOT : village
    USER |o--o| RESOURCE : operator
    VILLAGE ||--o{ DEAL : village
    FARMER |o--o{ REQUEST : farmer
    PLOT |o--o{ REQUEST : plot
    DEAL |o--o{ REQUEST : deal
    REQUEST |o--o| REQUEST : parent
    RESOURCE ||--o{ SLOT : resource
    REQUEST |o--o{ SLOT : request
    REQUEST |o--o{ NOTICE : request
    USER |o--o{ NOTICE : sender
    RESOURCE ||--o| MACHINE : resource
    REQUEST ||--o{ JOB : request
    USER ||--o{ JOB : operator
    MACHINE ||--o{ JOB : machine
    RESOURCE |o--o{ JOB : attachment
    JOB ||--o{ FILL : job
    MACHINE ||--o{ FILL : machine
    REQUEST ||--o| LOAN : request
    MACHINE ||--o{ LOAN : machine
    MACHINE ||--o{ FAULT : machine
    JOB |o--o{ FAULT : job
    USER |o--o{ FAULT : mechanic
    MACHINE ||--o{ SERVICE : machine
    USER ||--o{ SERVICE : mechanic
    PART ||--o{ MOVEMENT : part
    SERVICE |o--o{ MOVEMENT : service
    CHARGE ||--o{ ATTEMPT : charge
    USER ||--o{ ATTEMPT : actor
    REQUEST ||--o{ CHARGE : request
    JOB |o--o{ CHARGE : job
    LOAN |o--o{ CHARGE : loan
    MACHINE ||--o{ CHARGE : machine
    VILLAGE ||--o{ CHARGE : village
    CHARGE ||--o{ RECEIPT : charge
    USER ||--o{ RECEIPT : actor
    REQUEST ||--o| CREDIT : request
    JOB ||--o| WAGE : job
    MACHINE ||--o{ COMMITMENT : machine
```

## Mobile review · zero additional migrations

Reuse Django DB sessions, user → resource → slot for assignment, job.operator for execution, job.photo and server assent timestamp for proof, event(actor,token) for retries and charge → receipt for cash. No preview persistence. No devices, tokens, coordinates, preferences, attachment table, client store or sync cursor. Verify field and ledger initial migrations against the same fixture after desk, then check for migration drift. [Editable ER detail](diagrams/mobile-er.svg) isolates the relevant keys from the full model above.
