# One release for desk and phone

After approval, B records the actual existing host privately at H1. Proposed URL pattern `https://<approved-host>/work/` is unprovisioned. Use relative URLs only. Configure host, TLS, cookies, allowed origins and secrets per [deployment](deployment.md). Supply named demo usernames and disposable passwords privately to role holders, rotate after demo. No credentials in URLs, screenshots, source or manifest.

1. Development uses the setup commands in deployment on laptop loopback. Test two browser profiles. For real phone use the approved HTTPS host or an existing trusted TLS endpoint on a private LAN with reachable DNS and client isolation disabled. Phone localhost points at the phone. Never expose runserver or Postgres.
2. H3 verify health and sign-in. H18 build the same green revision using the hosted release commands including collectstatic. B links manifest from base with name Dharti Work, start_url /work/, scope /, display standalone, theme colour and 192/512 PNG icons. Serve manifest with correct MIME and public static URLs. No service worker. Version assets and test cold launch.
3. H20 open URL in Android Chrome, use Install app or Add to Home screen if offered. On iPhone Safari use Share → Add to Home Screen if available. Launch, log in separately if prompted, verify scope, keyboard, picker and logout. Browser tab is the supported fallback. Record device, OS, browser, URL, SHA and untested combinations. Check [installation options](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable).
4. Verify one real assignment, image rejection then success, no private cache on Back, replay and cross-profile totals via [test gate](testing-strategy.md). Require internet for approved provider proof. Rehearse with simulated records.

## Distribution trade-offs and outage drill

Expo Go assumes an Expo rewrite and compatible modules. Development builds and Capacitor Android require a native toolchain. Sideloading a signed APK adds device policy checks and excludes iOS. An iOS simulator cannot establish actual camera behaviour. Device builds need provisioning. None warrants a store, build service or second artifact.

Preinstall dependencies and collect assets locally, seed a separate DB and open two isolated laptop profiles, one at 360 px with a small synthetic JPEG. With existing trusted LAN TLS use the actual phone against that laptop instead. Disconnect WAN and run reserve → sign → cash → bill. If host fails, start a fresh labelled local scenario after recording uncertain operations. Never merge offline demo records or resubmit provider requests. Without LAN TLS disclose desktop emulation. Without internet show queued messages and separate authorised prior evidence only.
