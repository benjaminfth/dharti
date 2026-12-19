# Developer 3 · Operator PWA and WhatsApp integration

Own mobile/ and desk/whatsapp/ exclusively. Implement operator UI, device tests, distribution, WhatsApp server adapter, message endpoints, React Messages controls and provider tests. Use A’s gated notice services. No direct database access or migrations.

Use the [roadmap](../docs/24-hour-roadmap.md) for ordering. P1 is deferred unless promoted. Estimates exclude additional React setup and integration review.

| Ticket | Priority | Min | Needs | Refs | Implementation | Acceptance |
|---|---|---|---|---|---|---|
| C01 · Operator and WhatsApp readiness | P0 | 60 | - | R31,R33 | Agree assignment and notice examples with A and B. Check consent, joined allowlist and sandbox availability. Prepare 360px mock Work | Show labelled fixture and record access gaps without sending |
| C02 · Operator shell and login | P0 | 90 | C01 | R29,R31 | Build mobile navigation and named session login with CSRF, logout and expired state | Wrong credentials and Back after logout expose no private data |
| C03 · Work and assigned start | P0 | 60 | C02,B04 for live start | R10,R31 | Show assigned day cards, versioned start, initial reading and empty state | Other operator sees no assignment. Stale start conflicts and exact retry starts once |
| C04 · Phone work card | P0 | 90 | C03,B13 for live preview | R11,R31 | Show server quote, invalidate assent after edits and discard stale previews. Capture private evidence with picker fallback | 360px manual run, bad image rejected, safe retry |
| C05 · Finish and recovery | P0 | 60 | C04,B05 for live finish | R11,R30 | Freeze evidence and assent for multipart submit. Keep original file and UUID for uncertain retry | Lost response produces one job and bill. Changed evidence conflicts |
| C06 · Operator cash | P0 | 60 | C05,B20 for live cash | R23,R31 | Display own lines and simulated cash only. Refresh after acknowledgement | ₹1,000 on ₹3,000 leaves ₹2,000. No duplicate or blind retry |
| C07 · WhatsApp delivery | P0 | 90 | C01,A07 for integration | R05,R33 | Build server-only Twilio adapter, Hindi template and protected send and refresh routes. Use A’s gated claim and result operations | Test unjoined, stale, timeout, duplicate and delivered SID cases. No automatic resend |
| C08 · WhatsApp controls and proof | P0 | 60 | C07,A14 | R05,R33 | Build React Messages preview, explicit Send, status refresh and uncertain outcome review. Keep controls off operator screens | Dispatcher sees pending versus delivered. Verify joined handset only with explicit permission |
| C09 · Install manifest and icons | P1 | 30 | C02 | R31 | Add scoped manifest and launch icons | Verify standalone launch or record browser fallback |
| C10 · Device and release verification | P0 | 60 | C05,C06,C08 | R29,R31 | Test narrow layout, Hindi, picker fallback, expiry, retry and cold launch. Exclude mocks from release | Record device and SHA, unsupported platforms and actual desk balance after ₹500 test capture |
