# Dharti in the field

[ADR 05](architecture-decisions.md) targets the operator standing beside the machine. The farmer checks measurements on that device and receives WhatsApp on their own. Dispatchers and owners benefit from immediate records. Keep schedule optimisation, intake, message controls, counter custody, workshop administration, checkout, reports and exports on desktop. A mechanic phone queue could help later if faults become a priority.

## Technology decision

Relative estimates assume the documented Python, HTML and JS baseline. Native experience is unknown. Effort here measures additional client setup and integration risk over existing pages, excluding business features. Confirm skills at H0.

| Client | Speed and familiarity | Reuse and API fit | Android / iOS, UI and hardware | Offline potential | Distribution and 24 h verdict |
|---|---|---|---|---|---|
| PWA | Fast, existing skills | Same templates, forms, cookie and CSRF | Both browsers, custom touch layout, picker varies | Optional cache, intentionally online | One HTTPS release, lowest risk |
| Capacitor | Medium, JS plus platform tools | Reuse CSS and JS, packaged shell needs assets and origin/session plan for rendered HTML | Both, WebView UI and native plugins | Bundled shell plus custom sync | Android Studio build and signed iOS path add risk without needed device gain |
| React Native + Expo | Medium if React known, unconfirmed | Rewrite views, add JSON reads and session integration | Both, native controls, camera modules | Local DB possible, custom reconciliation | Expo Go for supported modules, separate dev build otherwise. Too many interfaces |
| Flutter | Slow without Dart experience | New widgets, JSON reads and cookie handling | Both, consistent widgets and plugins | Local DB plus sync work | SDK and platform builds compete with testing |
| Kotlin Android + Swift iOS | Slowest, two skill sets | Two UI and transport implementations | Highest platform fit and device access | Strong local APIs, two sync paths | APK covers Android alone, iOS signing and device QA separate. Reject |

## Runtime and file map

Open /work/ by URL or from the optional manifest. Anonymous launch shows a login link on the 401 page. After login use a validated same-origin role landing. Browser links and anchored sections handle navigation. Django renders server state. Use one small script per feature, no router, observable store or hydration. [Screen states](mobile-screen-inventory.md) own presentation and [integration](mobile-integration.md) owns submission semantics.

Proposed mobile-specific files within the [existing project](git-strategy.md), including shared dependencies. No files here are scaffolded yet.

```text
config/{settings,urls}.py                         A · host and session
shared/{permissions,commands,flows,errors}.py     A · application boundaries
desk/templates/desk/login.html                   A
templates/base.html                              B
templates/shared/{field,status,alert,nav}.html    B
static/shared/{tokens.css,components.css,forms.js}
static/shared/{app.webmanifest,icon-192.png,icon-512.png}
field/templates/field/{work,visit,review}.html   B
field/static/field/{screens.css,actions.js}
ledger/templates/ledger/{collections,cash}.html C
ledger/static/ledger/{screens.css,actions.js}
{desk,field,ledger}/{views,forms,queries,services,urls}.py
{desk,field,ledger}/tests/test_views.py          respective owner
integration/{test_journey,test_races}.py         B
ops/{release,smoke,backup}.md                    B
```

Keep apps/web and apps/mobile as layouts, apps/api as existing views, packages/shared as shared/ and static/shared/. packages/api-client maps to B’s forms.js, packages/contracts to A’s OpenAPI, packages/validation to each owner's Django Forms and domain validators. Render enum options and limits from Python. Use the schema examples for contract tests and JSDoc shapes for Ack, Error and WorkQuote checked against those fixtures. Skip generated SDKs for three response shapes. Generate types from OpenAPI if a separate typed consumer appears. Share tokens and partials directly. Keep provider SDKs behind backend adapters so tests can substitute transport alone.

## Capability budget

Focused person-minutes are portions of [tickets](scope.md), overlapping for shared operations. Deferred figures are rough additional estimates. Impact is predicted judging value.

| Feature | Level · complexity · min | Use and dependency | Impact |
|---|---|---|---|
| Named login and launch | P0 M 45 | Secure shared handset, Django session and role nav | High |
| Work list and start | P0 M 90 | Avoid calls for assignments, scoped day query and version | High |
| Camera or picker | P0 L 25 | Capture field proof via file input with rear camera hint and alternate picker | High |
| Image upload | P0 H 60 | Private evidence via multipart and Pillow | High |
| Quote and assent | P0 H 90 | Explain exclusions before posting, ledger preview and farmer tap | High |
| Uncertain submit recovery | P0 H 60 | Prevent duplicate billing via shared helper and gate | High |
| Cash | P0 M 45 | Avoid retyping collections, own charge only | High |
| WhatsApp | P0 H 150 | Confirmation on farmer phone via A01/A07 and authorised Twilio send | High |
| Payment checkout | P0 H 150 | C04/C07 desktop Razorpay Test only, verify capture server-side | High |
| Install shortcut | P1 L 30 | Repeat launch via manifest and icons | Low |
| Fuel logging | P1 M 60 | Machine cost via existing fuel command | Medium |
| Fault alert | P1 H 90+ | Report stopped machine via fleet command, needs desk recovery too | High |
| QR / barcode | P2 M 90 each | Identify tagged tools with labels, decoder and camera permission | Low |
| Push | P3 H 240+ | Dispatch alert needs subscriptions, worker and sender | Low |
| SMS | P3 M 120+ | Alternate contact needs consent and another channel | Low |
| GPS | P3 M 120+ | Location proof needs permission, retention rules and accuracy handling | Low |
| Drawn signature | P3 M 120+ | Canvas mark needs private storage, adds little beyond affirmative tap | Low |
| Offline reads | P3 H 240+ | Field reference needs safe per-user cache and expiry | Medium |
| Background sync | P3 H 480–960+ | Deferred uploads need encrypted queue, conflict and retry handling | Medium |
| Biometrics | P3 H 240+ | Faster login needs credential enrolment and recovery | Low |

See [MDN installation guidance](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable) and [capture compatibility](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/capture). A camera hint cannot guarantee direct camera access.
