# MedFlow — System Architecture

## Decisions

| ID | Decision | Reason | Trade-off |
|---|---|---|---|
| ADR-1 | Modular monolith | one team; strong transactions across clinical, finance, stock | module boundaries need discipline |
| ADR-2 | Shared schema, `clinic_id` + RLS | cheap to run, one migration path | isolation needs rigorous tests |
| ADR-3 | FastAPI, SQLAlchemy 2 async, Pydantic 2 | required stack, typed contracts | async discipline |
| ADR-4 | PostgreSQL 16 with exclusion constraints | correctness lives in the database | PostgreSQL-specific |
| ADR-5 | Celery + Redis fed by a transactional outbox | no lost or phantom messages | handlers must be idempotent |
| ADR-6 | React, TypeScript, Vite SPA; client generated from OpenAPI | one source of types | no server rendering (not needed behind login) |
| ADR-7 | S3-compatible private storage (MinIO in development) | no files on app disks | provider must satisfy data location |
| ADR-8 | Access JWT in memory, refresh token in HttpOnly cookie | limits token theft by XSS | CSRF protection on cookie endpoints |
| ADR-9 | Netlify serves only public static material (these docs) | it cannot run FastAPI or PostgreSQL, and patient data must not pass through it | the app needs its own server |

## Containers

```mermaid
flowchart LR
  U[Browser] -->|HTTPS| P[Reverse proxy]
  P --> S[React static files]
  P --> A[FastAPI /api/v1]
  A --> DB[(PostgreSQL)]
  A --> R[(Redis)]
  A --> O[(Private object storage)]
  W[Celery worker and beat] --> DB
  W --> R
  W --> X[Telegram, SMS, Email]
  C[Click, Payme] -->|callbacks| P
```

## Backend layout

```
backend/app/
  core/            config, database, security, errors, logging
  modules/<name>/  router, schemas, service, repository, models, permissions
  integrations/    payments, messaging, storage (interface + adapters)
  tasks/           outbox, reminders, reports
backend/migrations/
backend/tests/
```

The brief suggests folders by layer. We propose grouping by module (same layers inside) so 15 modules stay navigable. Modules call each other through services only, enforced by import-linter in CI.

## Request flow

Request id → rate limit → authentication → permission check → transaction sets `app.clinic_id` → service → repository → audit and outbox rows in the same transaction → commit → response.

## Frontend layout

`src/{app,components,layouts,features,pages,services,hooks,stores,types,utils,locales,assets}`. Server state in TanStack Query; small client state in Zustand; React Hook Form + Zod; route and element guards from permissions returned by `/me`.

## Connectivity

Clinic internet may be unstable: offline banner, safe retries of idempotent writes, warning before leaving unsaved work. No offline copy of medical data in the browser.
