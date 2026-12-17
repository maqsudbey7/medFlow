# MedFlow — Testing Strategy

| Level | Tool | Focus |
|---|---|---|
| Unit | pytest, Vitest | money, allocation, compensation, availability, FDI and surface rules |
| Integration and API | pytest with real PostgreSQL | services, constraints, permissions, RLS |
| Concurrency | parallel transactions | double booking, last stock unit, double payment, numbering |
| Property | Hypothesis | balances and ledgers stay consistent |
| Component | Testing Library | forms, validation, permission UI, navigation |
| End-to-end | Playwright on desktop, tablet, phone | critical workflows |
| Security | pytest, ZAP baseline, dependency scan | tokens, revocation, files, tenants |
| Load | k6 | NFR-1, NFR-2 |

## End-to-end scenarios
Register → book → check in → chart update → plan → approve → complete → invoice → partial payment → material consumption → refund approval. Also: double booking rejected, lapsed subscription read-only, cross-tenant attempt fails.

## CI gates
Lint, type check (mypy, tsc), tests, migration up and down, route-permission test, RLS coverage test, translation-key test, secret scan. Coverage 90% for finance, inventory, scheduling, authorisation; 75% overall. Synthetic data only.
