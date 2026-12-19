# B · Developer 2 · field

All rows assigned to developer 2. Minutes include focused tests. Work in listed order within a milestone, moving unblocked rows ahead of blocked ones. Same milestone across letters runs in parallel. Dependency column names required merges or local prerequisites. Use [handoff fixtures](../docs/dependency-map.md) before merge.

Affected paths for every row are field/models.py and migrations for persistence, services.py and queries.py for rules, views.py, forms.py, urls.py, templates/field/ and static/field/ for screens, tests/test_<ticket>.py for evidence. Only touch the subset required. Shared exceptions follow [ownership](../docs/developer-ownership.md). Requirement numbers refer to [pass conditions](../docs/requirements.md).

**Done for every row** means the stated acceptance test passes, negative cases run, any affected contract change reviewed, patch integrated on green main and evidence or remaining gaps recorded. Do not mark blocked tests as passed.

| ID and deliverable | Priority | Min | Needs | Refs | Implementation | Acceptance test |
|---|---|---|---|---|---|---|
| B01 · Phone and host reconnaissance | P0 | 60 | - | R31 | Check browser upload, network and host. Provide mock visit and flags | Open handset form prototype and verify image selection |
| B02 · Field services and forms | P0 | 90 | B01 | R10,R11 | Prepare start and finish validators and field models using frozen FK names | Reject decreasing readings, idle above elapsed and missing assent |
| B03 · Deploy early shell | P0 | 60 | B01, A02 for host | R10,R31 | Land shared base and fetch helper, prepare environment, health probe and local backup using A scaffold | Log in on target URL or document local switch |
| B04 · Field migration and assigned start | P0 | 60 | B02 models,A03 | R10 | Apply field schema and link assigned operator to reserved request | Different operator denied, duplicate start blocked |
| B05 · Sign visit | P0 | 60 | B04 | R10,R11 | Close job with private photo and assent via shared flow | Integration fixture signs and rolls back on posting error |
| B06 · Phone work card | P0 | 90 | B01, B05 for merge | R11,R31 | Show actual bill preview and capture evidence with retry | 360px manual run, bad image rejected, safe retry |
| B07 · Field integration tests | P0 | 60 | B06 | R10,R31 | Exercise job and confirmation from real desk reservation | Verify persisted readings and bill against C |
| B08 · Fuel receipts | P1 | 60 | B05 | R13 | Add repeated fills and link machine automatically | Two fills counted once each |
| B09 · Counter custody | P1 | 90 | B05 | R14,R15 | Checkout and return tagged assets, show overdue and refund | Three days late, damage ₹250, repeat return denied |
| B10 · Fault queue | P1 | 90 | B05 | R19,R20 | Quarantine machine, close interrupted work and call dispatch | Alert visible, repair cannot auto-rebook |
| B11 · Maintenance and stock | P1 | 90 | B10 | R17,R18 | Add threshold list, service action and signed parts movements | Flag 80 overdue, race last spare and prevent negative |
| B12 · Deployment recovery | P0 | 60 | B07 | R29,R31 | Rehearse backup restore, health and role smoke | Timed reset and local server login without WAN |
| B13 · Preview endpoint and retry states | P0 | 90 | B02 validators,C02,A13 | R11,R31 | Scoped quote view, invalidate edited review, freeze payload on uncertainty | 409 closed job, one sign after lost response |
| B14 · Install manifest and icons | P1 | 30 | B03 | R31 | Add scoped manifest and launch icons | Verify standalone launch or record browser fallback |

P0 10.5 h. B14 and B08 conditional (1.5 h). B09–11 deferred. Follow the revised roadmap for split tickets and gates. Sole owner of mobile foundation, navigation, shared components, forms.js and manifest. Own Work, quote route, evidence and phone QA. Test repeated uploads and stale assent.
