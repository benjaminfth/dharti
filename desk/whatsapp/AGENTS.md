# desk/whatsapp · Developer 3

Read root AGENTS.md, planning/tasks/developer-3.md, planning/docs/developer-ownership.md and planning/docs/testing-strategy.md. Own mobile/ and desk/whatsapp/ exclusively. Implement operator UI, device tests, distribution, WhatsApp server adapter, message endpoints, React Messages controls and provider tests. Use A’s gated notice services. No direct database access or migrations.

In this subtree C owns all WhatsApp code. Use mocked SDK transport unless a human explicitly authorizes a live send. Never log contact details or secrets.
