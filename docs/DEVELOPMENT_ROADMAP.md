# MedFlow — Development Roadmap

No dates are given: they depend on team and pilot availability. Each phase ends with review, tests, fixes, documentation, limitations report and approval.

| Phase | Deliverable | Exit criteria |
|---|---|---|
| 1 Analysis | these documents | owner approval, open questions answered |
| 2 Database | models, migrations, RLS, seed | migrate up and down; isolation tests green |
| 3 Foundation | skeleton, Docker Compose, CI, errors, logging, design tokens | one command starts the stack |
| 4 Auth, RBAC, tenancy | login, sessions, MFA, permissions, audit | security tests green |
| 5 Clinic, branches, staff | setup screens, schedules | a clinic can be fully configured |
| 6 Patients and documents | records, search, files, Excel import | registration journey passes |
| 7 Odontogram | chart, history, touch | dentist usability check |
| 8 Plans and service core | plans, consent, completion, notes | J3 passes |
| 9 Appointments | calendar, queue, concurrency | J1, J2 pass |
| 10 Services and pricing | price history, branch prices, norms | price change leaves history intact |
| 11 Finance, basic reminders and dashboard | invoices, payments, refunds, shifts | J4, J5 pass — **MVP pilot** |
| 12 Inventory | ledger, purchasing, consumption | J6 passes |
| 13 Laboratory | orders | J7 passes |
| 14 CRM | Telegram, SMS, recall | no duplicate sends under retry |
| 15 Analytics | KPIs, exports | figures reconcile with records |
| 16 UI polish | mobile, accessibility, translations | pilot feedback closed |
| 17 SaaS admin | plans, entitlements, lapse | J9 passes |
| 18 Hardening | audit, load test, restore drill, production | go-live checklist signed |

Every phase ships its own screens; Phase 16 is polish, not first integration.
