# MedFlow — Software Requirements

Priority: **M** = MVP, **V** = version 1.

## Functional requirements

| ID | Requirement | P |
|---|---|---|
| AUTH-1 | Sign in by phone or email and password; Argon2id; rate limit and lockout | M |
| AUTH-2 | Short access token, rotating refresh token, reuse detection, session list and revoke | M |
| AUTH-3 | TOTP MFA, mandatory for super admin and clinic owner | M |
| AUTH-4 | Staff invitations and password reset with single-use expiring tokens | M |
| RBAC-1 | Explicit permissions; editable roles; scope own / assigned / branch / clinic | M |
| RBAC-2 | Nobody can grant a permission they do not hold | M |
| TEN-1 | Tenant comes from the session, never from client input; RLS as second barrier | M |
| ORG-1 | Branches, rooms, staff, working hours, breaks, time off | M |
| PAT-1 | Create, edit, archive patient; per-clinic patient number | M |
| PAT-2 | Search by name (Latin or Cyrillic), phone, number; filter, sort, cursor pagination | M |
| PAT-3 | Duplicate warning on create (phone, name + birth date) | M |
| PAT-4 | Merge with special permission, second approver, preview, audit | V |
| PAT-5 | Allergies and alerts visible on every clinical screen | M |
| APT-1 | Day, week, month calendar per doctor and room | M |
| APT-2 | Database-enforced no overlap for doctor and room | M |
| APT-3 | Status transitions with history | M |
| APT-4 | Availability from hours, breaks, exceptions, duration, branch time zone | M |
| APT-5 | Waiting list and recurring series | V |
| DEN-1 | FDI chart for permanent, primary and mixed dentition | M |
| DEN-2 | Surface selection M, D, O/I, B, L | M |
| DEN-3 | Separate layers: existing condition, planned, completed | M |
| DEN-4 | Append-only history; chart as of a date | M |
| DEN-5 | Mouse, touch, keyboard; legend; unsaved-change warning | M |
| DEN-6 | Images linked to patient, tooth, treatment | V |
| PLN-1 | Multi-phase plans with teeth, doctor, price snapshot, total | M |
| PLN-2 | Approve or reject with consent; approved plan is immutable, changes create a new version | M |
| PLN-3 | Completion is an explicit action by a permitted user | M |
| SRV-1 | Service catalog; effective-dated clinic and branch prices | M |
| FIN-1 | Invoices from completed work; immutable after issue | M |
| FIN-2 | Partial payments, explicit allocations, advances | M |
| FIN-3 | Authorised refunds; discount limits per role | M |
| FIN-4 | Cash shifts, cash ledger, reconciliation | M |
| FIN-5 | Expenses and doctor compensation | V |
| FIN-6 | Click and Payme through verified, idempotent server callbacks | V |
| INV-1 | Ledger-based stock, batches, expiry, no negative stock | V |
| INV-2 | Purchasing, receiving, transfers, valuation, consumption per treatment | V |
| LAB-1 | Lab orders, status history, files, cost, remake | V |
| CRM-1 | Telegram reminders honouring consent, without duplicates | M |
| CRM-2 | SMS, recall campaigns, feedback, uz/ru templates | V |
| DOC-1 | Private storage, short-lived signed download, upload checks, access log | M |
| DOC-2 | PDF: plan, invoice, receipt, consent | M |
| ANL-1 | KPIs from PRODUCT_REQUIREMENTS §7 with date and branch filters, export | V |
| SAS-1 | Plans, trial, entitlements, limits, read-only on lapse | V |
| SAS-2 | Super admin sees no medical content; support access is approved and time-limited | V |
| I18N-1 | Every UI string is a translation key (uz-Latn, ru); CI fails on missing keys | M |

## Non-functional requirements (proposed targets)

| ID | Requirement |
|---|---|
| NFR-1 | API p95 < 400 ms read, < 800 ms write at 200 concurrent users |
| NFR-2 | Patient search p95 < 300 ms with 100 000 patients in a clinic |
| NFR-3 | 99.5% monthly availability in clinic hours |
| NFR-4 | RPO ≤ 15 minutes, RTO ≤ 4 hours |
| NFR-5 | First useful screen < 3 s on a mid-range phone over 4G |
| NFR-6 | WCAG 2.1 AA contrast and keyboard access in core flows |
| NFR-7 | Latest two versions of Chrome, Edge, Safari, Firefox |
| NFR-8 | Stateless API; no local file state |
| NFR-9 | No personal or medical data in application logs |

## Default role permissions

F = full in clinic, B = own branches, A = assigned or own records, R = read only, — = none. Clinics can edit roles.

| Area | Owner | Admin | Reception | Doctor | Assistant | Cashier | Accountant | Inventory | Lab |
|---|---|---|---|---|---|---|---|---|---|
| patient demographics | F | F | B | A | A R | B R | — | — | order only |
| clinical record | R | — | alerts R | A | A R | — | — | — | order only |
| appointment | F | B | B | A | A R | B R | — | — | — |
| treatment plan | R | B R | totals R | A | A R | B R | — | — | — |
| invoice / payment | F | B | B R | A R | — | B | R | — | — |
| refund approval | F | — | — | — | — | — | — | — | — |
| expense / financial report | F | — | — | — | — | — | F | — | — |
| inventory | F | B R | — | — | usage | — | R | B | — |
| lab order | F | B | R | A | A R | — | cost R | — | A |
| staff / roles | F | staff only | — | — | — | — | — | — | — |
| audit / security | F | — | — | — | — | — | — | — | — |

Patient accounts (role K) are a later, separate portal surface.

## Definition of Done

Business rule satisfied; backend works; migration written; authorisation and tenant isolation tested; UI integrated with loading, empty, error and permission states; localised validation; tests pass; documentation updated.
