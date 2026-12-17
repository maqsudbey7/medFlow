# MedFlow — Tenant Isolation Strategy

Four independent layers, so one bug does not leak data.

1. **Identity.** `clinic_id` comes from the server-side session. Users of several clinics pick one and get a new token.
2. **Application.** Repositories require a `TenantContext`; branch restrictions come from the member's branches.
3. **Database RLS.** The API connects as `medflow_app` (not owner, no `BYPASSRLS`); migrations use another role. Each transaction runs `SELECT set_config('app.clinic_id', :id, true)`.

```sql
ALTER TABLE patients ENABLE ROW LEVEL SECURITY;
ALTER TABLE patients FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant ON patients
  USING (clinic_id = NULLIF(current_setting('app.clinic_id', true), '')::uuid)
  WITH CHECK (clinic_id = NULLIF(current_setting('app.clinic_id', true), '')::uuid);
```

No context means no rows, and the setting ends with the transaction, so pooled connections cannot carry a tenant over.

4. **Referential.** Composite foreign keys `(clinic_id, id)` make cross-tenant links impossible.

## Outside the request path
- Jobs carry `clinic_id` and set the same context; the outbox dispatcher has a role limited to the outbox.
- Webhooks verify authenticity first, then set context.
- Cache, storage, export and rate-limit keys are prefixed with the clinic id.
- Global tables are reached only through dedicated services.
- Platform endpoints use a role that cannot read clinical tables.

## Mandatory tests
- Every tenant table: tenant B cannot select, insert, update or delete tenant A rows, using the real app role.
- Every endpoint with an id: tenant B gets 404 (generated from the route list).
- Cross-tenant foreign key insert fails.
- Query without context returns nothing; connection reuse does not leak.
- A check fails if a table with `clinic_id` lacks forced RLS.
