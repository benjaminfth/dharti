# Dharti Agri Rentals

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

The dispatcher answers farmer calls, reviews outstanding requests and checks which machinery and operators can cover work. Dispatch leads the desktop experience. Owners need an operational overview with access to dispatch. Mechanics and operators have separate role-scoped workspaces.

## Product Purpose

Help an agricultural rental team near Indore follow a farmer's request from a missed call to a fair reservation, completed job and payment.

## Operating Context

Staff share a fleet and field operators. Requests have a service, field and time window. Travel, leave and existing slots constrain capacity. Workdays follow Asia/Kolkata. Phone operators use the online PWA.

## Capabilities and Constraints

Django owns identity and permissions. React uses same-origin reads. Preserve queue order, protect customer details, label test money, and confirm durable changes on the server. Never calculate prices on the client or retain private drafts offline.

## Evidence on Hand

See [requirements](planning/docs/requirements.md), [screen map](planning/docs/ui-ux.md), [API](planning/docs/openapi.yaml) and [synthetic fixtures](desk/seed.py). Operational data comes from the signed-in environment. Billing and field execution depend on separate integrations.

## Accessibility & Inclusion

Maintain visible keyboard focus, text equivalents for color, 44 px controls, Devanagari fallbacks and readable layouts from 360 CSS pixels.
