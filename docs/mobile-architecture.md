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

Developer 3 owns this entire presentation subtree. It is a template and asset directory in the [existing repository](git-strategy.md). No Django app registration or extra backend. A configures discovery and B supplies authorised contexts under the [contract](mobile-contract-fixtures.md). Only templates and production static files enter the release.

```text
mobile/
  AGENTS.md
  templates/mobile/
    base.html  login.html  expired.html  work.html  cash.html
    parts/{navigation,alert,assignment,visit,review,receipt}.html
  static/mobile/
    mobile.css  client.js  auth.js  work.js  cash.js
    app.webmanifest  icon-192.png  icon-512.png
  tests/
    fixtures/{session,work,quote,cash,errors}.json
    preview.html  journeys.md  device-matrix.md
  release/{build,distribution,rollback}.md
```

C starts with isolated fixture previews and implements the same-origin mobile client, typed response examples, forms, accessibility and tests. Use shared design token values from [UI](ui-ux.md) and A’s read-only CSS variables with local fallback values. Mobile navigation and CSS remain independent of desktop markup. Server templates use escaped values and simple display conditions. Keep calculations, eligibility and permissions in A/B services. No generated SDK or platform package. C alone changes mobile implementation after approval.

## Capability budget

Focused person-minutes are portions of [tickets](scope.md), overlapping for shared operations. Deferred figures are rough additional estimates. Impact is predicted judging value.

| Feature | Level · complexity · min | Use and dependency | Impact |
|---|---|---|---|
| Named login and launch | P0 M 45 | Secure shared handset, Django session and role nav | High |
| Work list and start | P0 M 90 | Avoid calls for assignments, scoped day query and version | High |
| Camera or picker | P0 L 25 | Capture field proof via file input with rear camera hint and alternate picker | High |
| Image upload | P0 H 60 | Private evidence via multipart and Pillow | High |
| Quote and assent | P0 H 90 | Explain exclusions before posting, ledger preview and farmer tap | High |
| Uncertain submit recovery | P0 H 60 | Prevent duplicate billing via mobile client and gate | High |
| Cash | P0 M 45 | Avoid retyping collections, own charge only | High |
| WhatsApp | P0 H 150 | Confirmation on farmer phone via A01/A09 and authorised Twilio send | High |
| Payment checkout | P0 H 150 | B07 desktop Razorpay Test only, verify capture server-side | High |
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
