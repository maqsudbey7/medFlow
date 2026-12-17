# MedFlow — API Specification

Base path `/api/v1`, JSON. Once code exists, the generated OpenAPI is authoritative.

## Conventions
- `Authorization: Bearer <access token>`. Tenant and user come from the token; a `clinic_id` sent by the client is rejected.
- `branch_id` filters are checked against the member's branches.
- Lists: `?limit=` (default 25, max 100), `&cursor=`, `&sort=-created_at`. Response `{items, next_cursor}`.
- Errors: RFC 9457 problem JSON with a stable `code` the client translates. Another tenant's record returns **404**.
- 409 conflict (double booking, stale `version`), 422 validation, 429 rate limit, 402 `subscription_read_only`.
- `Idempotency-Key` required for payments, refunds, stock movements, booking.
- Money is a decimal string; time is ISO 8601 with offset.

## Endpoint catalog

| Area | Endpoints | Permission family |
|---|---|---|
| Auth | `POST /auth/login`, `/auth/mfa/verify`, `/auth/refresh`, `/auth/logout`, `/auth/select-clinic`, `/auth/password/forgot`, `/auth/password/reset`, `/auth/invitations/accept`; `GET /me`; `GET /me/sessions`; `DELETE /me/sessions/{id}`; `POST /me/mfa` | public / self |
| Organisation | `GET,PATCH /clinic`; `/branches`; `/rooms`; `/staff`; `POST /staff/invite`, `/staff/{id}/deactivate`; `/roles`; `PUT /roles/{id}/permissions`, `/staff/{id}/roles`; `GET /permissions`; `GET,PUT /settings` | clinic, branch, staff, role |
| Doctors | `/doctors`, `/doctors/{id}/schedules`, `/schedule-exceptions`, `/doctors/{id}/services`, `/doctors/{id}/compensation-rules` | staff, compensation |
| Patients | `GET,POST /patients`; `GET,PATCH /patients/{id}`; `POST /patients/check-duplicates`, `/patients/{id}/archive`, `/patients/{id}/restore`; `/patient-merges`, `/patient-merges/{id}/approve`; `/patients/{id}/{contacts,allergies,medical-history,vitals,consents,timeline,balance}` | patient |
| Clinical | `/patients/{id}/notes`; `POST /notes/{id}/sign`, `/notes/{id}/amend`; `GET /patients/{id}/odontogram?at=`; `POST /patients/{id}/odontogram/records`; `POST /odontogram/records/{id}/correct`, `/resolve`; `/dental-conditions` | clinical |
| Plans | `/treatment-plans`; `/treatment-plans/{id}/items`; `POST /treatment-plans/{id}/{propose,approve,reject,new-version,cancel}`; `POST /treatments`, `/treatments/{id}/void`, `/treatments/{id}/materials` | plan, treatment |
| Appointments | `GET,POST /appointments`; `GET,PATCH /appointments/{id}`; `POST /appointments/{id}/{reschedule,confirm,check-in,start,complete,cancel,no-show}`; `GET /availability`, `/queue`; `/waiting-list`; `/appointment-series` | appointment |
| Services | `/service-categories`, `/services`, `/services/{id}/prices`, `/services/{id}/materials` | service |
| Finance | `/invoices`; `POST /invoices/{id}/{issue,void,credit-notes}`; `POST /payments`, `/payments/{id}/allocate`, `/refunds`, `/refunds/{id}/approve`, `/refunds/{id}/complete`; `/payment-methods`; `/cashboxes`, `/cashboxes/{id}/shifts/open`, `/shifts/{id}/close`, `/shifts/{id}/movements`; `/expenses`, `/expense-categories`; `POST /compensations/calculate`, `/compensations/{id}/approve`; `GET /payments/{id}/receipt.pdf` | invoice, payment, refund, cash, expense |
| Inventory | `/inventory/{items,categories,units,suppliers,locations}`; `GET /inventory/stock`, `/inventory/alerts`; `POST /inventory/{receipts,consumptions,adjustments,writeoffs}`; `/inventory/transfers`; `/purchase-orders` | inventory |
| Laboratory | `/lab/partners`, `/lab/orders`, `POST /lab/orders/{id}/status`, `/lab/orders/{id}/files` | lab |
| CRM | `/notification-templates`, `/notifications`, `PUT /patients/{id}/communication-preferences`, `/follow-ups`, `/campaigns`, `/feedback` | crm |
| Files | `POST /files/upload-intent`, `/files/{id}/complete`; `GET /files/{id}/download-url` (60 s, audited) | per linked record |
| Analytics | `GET /dashboard`, `/reports/{revenue,cash,expenses,operating-result,doctors,services,patients,retention,appointments,inventory,branches}`; `/exports` | report |
| Platform | `GET /subscription`, `/plans`, `/audit-logs`; `/platform/clinics`, `/platform/clinics/{id}/{suspend,reactivate}`, `/platform/plans`, `/platform/health`, `/platform/support-grants` | subscription, audit, platform |
| Webhooks | `POST /webhooks/click/prepare`, `/webhooks/click/complete`, `/webhooks/payme`, `/webhooks/telegram` | provider verification |
| Health | `GET /health/live`, `/health/ready` | public |

A patient portal will be a separate `/api/v1/portal` surface with its own identity.
