# MedFlow — UI/UX Guidelines and Page Map

## Principles
Plain Uzbek and Russian; one primary action per screen; common tasks in one or two interactions; smart defaults (today, current branch and doctor, full balance); destructive actions name the object and ask for confirmation; typed data is never lost on error.

## Layout
Desktop: collapsible sidebar, header (global search `Ctrl+K`, branch, notifications, language, profile), breadcrumbs, content, context actions top right. Details open in a drawer.

## Sidebar groups

| Group (uz) | Pages |
|---|---|
| Bosh sahifa | dashboard |
| Qabulxona | Kalendar, Navbat, Bemorlar |
| Klinika | Davolash rejalari, Laboratoriya |
| Moliya | Hisob-fakturalar, Toʻlovlar, Kassa, Xarajatlar |
| Ombor | Mahsulotlar, Kirim-chiqim, Xaridlar, Yetkazib beruvchilar |
| Aloqa | Eslatmalar, Kampaniyalar, Fikrlar |
| Hisobotlar | reports |
| Boshqaruv | Xodimlar, Rollar, Xizmatlar, Filiallar, Sozlamalar, Obuna, Audit |

## Page map

| Route | Page | Permission |
|---|---|---|
| /login, /invite/:token, /reset/:token | sign-in flows | public |
| / | role dashboard | signed in |
| /calendar, /queue | calendar, waiting queue | appointment.read |
| /patients, /patients/new | list, create | patient.read, patient.create |
| /patients/:id | overview with alerts | patient.read |
| /patients/:id/chart | odontogram | clinical.read |
| /patients/:id/{history,notes,plans,visits,payments,documents,messages} | tabs | per data |
| /plans, /plans/:id | treatment plans | plan.read |
| /lab, /lab/:id | lab orders | lab.read |
| /invoices, /invoices/:id, /payments, /cashbox, /expenses | finance | finance |
| /inventory/{items,movements,purchases,suppliers,transfers} | stock | inventory.read |
| /crm/{follow-ups,campaigns,templates,feedback} | CRM | crm.read |
| /reports/:name | analytics | report.read |
| /settings/{clinic,branches,rooms,staff,roles,services,integrations,notifications,subscription,audit,security} | administration | manage |
| /account | profile, sessions, MFA | signed in |
| /platform/{clinics,plans,health,support} | super admin layout | platform |

## Required states
Loading skeleton, empty with next action, error with retry, no permission, read-only subscription, offline.

## Odontogram interaction
Two arches in FDI order with permanent/primary toggle (mixed shows both). Selecting a tooth opens a panel with a five-surface diagram, conditions, history and plan. Layers existing / planned / completed are distinguished by pattern and icon, not colour alone. Keyboard: arrows move, Enter opens, M D O B L toggle surfaces. Explicit Save with a change summary; warning when leaving unsaved. Tablet shows one arch with targets ≥ 44 px; phone uses a quadrant picker and a large tooth.

## Mobile
Bottom navigation: Today, Patients, Search, Notifications, More. Tables become cards; calendar becomes an agenda.
