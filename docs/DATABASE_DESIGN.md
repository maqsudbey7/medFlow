# Baza (migratsiyalar 0001–0003)
Manba: `backend/migrations/versions/0001_foundation.py`.

```mermaid
erDiagram
  clinics ||--o{ branches : has
  clinics ||--o{ users : employs
  clinics ||--o{ roles : defines
  roles ||--o{ role_permissions : grants
  users ||--o{ user_roles : holds
  roles ||--o{ user_roles : assigned
  branches o|--o{ user_roles : limits
  users ||--o{ sessions : opens
  branches ||--o{ patients : registers
  patients ||--o{ patient_allergies : has
  clinics ||--o{ audit_logs : records
  users ||--o| doctors : is
  branches ||--o{ rooms : has
  doctors ||--o{ doctor_schedules : works
  doctors ||--o{ doctor_time_off : away
  doctors ||--o{ appointments : serves
  patients ||--o{ appointments : books
  rooms o|--o{ appointments : hosts
  appointments ||--o{ appointment_history : tracks
```

| Jadval | Maqsad | Muhim cheklovlar | Saqlash |
|---|---|---|---|
| clinics | Tenant; vaqt zonasi, valyuta, karta hisoblagichi | | o‘chirilmaydi |
| branches | Filial | UNIQUE(clinic_id,name) | faolsizlantiriladi |
| users | Xodim | UNIQUE(email), Argon2id xesh | faolsizlantiriladi |
| roles, role_permissions, permissions | RBAC | composite FK | sozlanadi, audit qilinadi |
| user_roles | Rol biriktirish; branch_id NULL = barcha filial | UNIQUE NULLS NOT DISTINCT | |
| sessions | Sessiya | token_hash UNIQUE | bekor qilinadi (tozalash vazifasi hali yo‘q) |
| login_attempts | Brute-force limiti (tenantsiz) | | tozalash vazifasi hali yo‘q |
| audit_logs | Faqat qo‘shiladi | UPDATE/DELETE huquqi yo‘q | o‘chirilmaydi |
| patients | Bemor | UNIQUE(clinic_id,card_number), versiya, trigram indeks | arxivlanadi |
| patient_allergies | Allergiya | retract (sabab, kim, qachon) | o‘chirilmaydi |
| doctors, rooms | Shifokor profili, xona | UNIQUE(user_id), UNIQUE(branch_id,name) | faolsizlantiriladi |
| doctor_schedules | Haftalik ish vaqti | end > start | almashtiriladi, audit |
| doctor_time_off | Ta’til | | bekor qilinadi |
| appointments | Qabul (timestamptz, versiya) | shifokor/xona/bemor bo‘yicha `EXCLUDE` | o‘chirilmaydi |
| appointment_history | Holat va vaqt tarixi | faqat qo‘shiladi | o‘chirilmaydi |

## Tenant qoidasi
Klinika jadvallarida `clinic_id` bor; bolalar `(clinic_id, id)` composite FK bilan bog‘lanadi, shuning uchun
boshqa klinika yozuviga havola qilib bo‘lmaydi. RLS `medflow_app` roliga qo‘llanadi (superuser emas, BYPASSRLS yo‘q).
`medflow_owner` faqat migratsiya, CLI va ikkita auth lookup funksiyasi uchun.

## Migratsiya strategiyasi
Faqat Alembic. Production'da chiqarilgan migratsiya o‘zgartirilmaydi, yangisi qo‘shiladi; oldidan backup.
`downgrade` faqat development/test uchun.

## 0003 jadvallari
services, service_prices (narx tarixi), dental_conditions, tooth_records (retract), treatment_plans,
treatment_items, cash_shifts (filialda bitta ochiq), invoices, invoice_items, payments (idempotency_key),
payment_allocations, refunds, expenses, inventory_items, stock_movements, lab_orders, tasks.
Ledger jadvallarida ilova rolining UPDATE/DELETE huquqi yo‘q yoki faqat bekor qilish ustunlariga bor.
