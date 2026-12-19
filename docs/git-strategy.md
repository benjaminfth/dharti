# Repository and integration

The planning package has README.md, AGENTS.md, docs/ indexed in README, tasks/developer-{1,2,3}.md, prompts/developer-{1,2,3}.md and four local instruction files. After approval use this complete target layout. Expand the app pattern once per Django domain.

```text
dharti/
  manage.py  requirements.txt  .env.example  .gitignore
  config/
    __init__.py  settings.py  urls.py  wsgi.py
  shared/
    __init__.py  apps.py  commands.py  errors.py  permissions.py  flows.py
    management/commands/seed_demo.py
    tests/test_commands.py
  templates/base.html
  static/shared/
    tokens.css  components.css  forms.js
  {desk,field,ledger}/
    AGENTS.md  __init__.py  apps.py  models.py  services.py  queries.py
    forms.py  views.py  urls.py  adapters.py  seed.py
    migrations/__init__.py
    templates/{app}/
      list.html  detail.html  form.html
    static/{app}/
      screens.css  actions.js
    tests/
      __init__.py  test_rules.py  test_views.py  test_<ticket>.py
  integration/
    __init__.py  test_desk.py  test_transactions.py
  mobile/
    AGENTS.md  templates/mobile/  static/mobile/  tests/  release/
  ops/
    release.md  smoke.md  backup.md
  demo/
    scenario.json  pitch.md  rehearsal.md
```

Use snake_case modules and fields, PascalCase models, app-namespaced template and URL names. Store upper-case environment keys only in .env.example with blanks. Supply real settings via runtime environment. Keep one lockfile. Apps use Django discovery, include package markers in command directories too.

1. A establishes green main and placeholder URL includes. Use separate clones or git worktree add -b a/A04-bundles ../desk-A04 main. A and B use separate local DBs. A owns integration/__init__.py and shared test setup. C uses fixtures and the integrated origin with no DB access. Never run two agents in one checkout.
2. Branch a/A04-bundles, b/B06-collections or c/C07-recovery per small ticket. Pull main every 60–90 minutes. Post a short PR with ticket, paths, contract impact, tests and manual evidence. Merge by squash after another owner checks shared or monetary changes. Small isolated changes can be reviewed synchronously.
3. Announce interface changes in team chat. A updates schema and OpenAPI first with consumers agreeing. Request edits from the owner, never auto-resolve shared-file conflicts. A merges in dependency order, B runs the cross-module smoke. See [migration rules](database-schema.md).
4. Tag green H6, H9, H14, H17 and release commits. Revert an isolated bad squash with git revert. For schema breakage roll forward with a reviewed migration or restore the matched pre-release DB into a separate instance and switch the app. Never force-push shared history or drop live tables.

### Three Codex sessions

Start each from its prompt plus the same approved branch. Have each session report changed paths before editing, show test output and leave a ticket handoff. Human owners review generated permission filters, Decimal arithmetic and transaction scope. Keep decisions in ADRs and one source of contracts. No plugin is required. If available, browser tools can check phone widths and print layouts, and local test or review skills can check one ticket at a time. Do not install tools or depend on undocumented skills.

Keep this single repository. The [mobile file map](mobile-architecture.md) extends the app pattern above. A reviews wire changes before parallel branches. A alone merges desktop JS, shared styles and template discovery. B supplies field and ledger contexts. C alone merges mobile/ and signs off phone behaviour. Include phone width, role pair and replay outcome on cross-client PRs. No generated clients or new package lock.
