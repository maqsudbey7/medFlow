# MedFlow — Product Requirements

## 1. Executive specification

MedFlow is a multi-tenant SaaS platform for a dental clinic's daily work: scheduling, patient records, odontogram, treatment plans, billing, inventory, laboratory and patient communication. First market: Uzbekistan (Uzbek Latin and Russian, UZS, Asia/Tashkent).

**Problem.** Clinics combine paper charts, phone calls, spreadsheets and chat apps. The results are missed visits, unclear debts, untraceable material use and no reliable view of performance.

**Value.** One record per patient, no double booking, every payment and material traceable, owner figures calculated from real data.

**Commercial model (assumption, to be validated).** Monthly subscription per clinic, tiered by branches and active staff; 14-day trial; data is never lost when a subscription lapses.

**Success measures (targets to validate in pilot).**

| Measure | Target |
|---|---|
| Book a known patient | ≤ 30 seconds |
| Register and book a new patient | ≤ 90 seconds |
| No-show rate after 3 months of reminders | 25% below clinic baseline |
| Cash shift differences | every one explained |
| Pilot clinic weekly active staff | ≥ 80% |

## 2. Users

| Role | Main job | Primary device |
|---|---|---|
| Super admin | tenants, plans, platform health | desktop |
| Clinic owner | results, money, staff | desktop, mobile |
| Administrator | daily operations | desktop |
| Receptionist | patients, bookings, queue | desktop |
| Doctor | history, chart, plan, notes | desktop, tablet |
| Assistant | tasks, material usage | tablet |
| Cashier | invoices, payments | desktop |
| Accountant | expenses, reconciliation, compensation | desktop |
| Inventory manager | stock, suppliers, expiry | desktop, tablet |
| Laboratory staff | orders and status | desktop, mobile |
| Patient | own visits and documents | mobile |

In version 1 dental laboratories are **partners and users of a clinic**. A standalone laboratory tenant serving many clinics is a different data-sharing model and is deferred (OPEN_QUESTIONS.md).

## 3. Scope by release

| Release | Content |
|---|---|
| **MVP (pilot)** | auth, RBAC, clinics/branches/staff, patients, appointments, odontogram, treatment plans, services, invoices, cash/card payments, Telegram reminders, basic dashboard |
| **V1** | inventory, laboratory, expenses, compensation, analytics, CRM, subscriptions, Click/Payme after provider verification |
| **Later** | patient portal/app, large-scale SMS campaigns, government integrations, AI assistance, standalone lab tenant |

## 4. Module breakdown

| # | Module | Key capabilities | Depends on | Phase |
|---|---|---|---|---|
| 01 | Dashboard | role dashboards from permissions and real queries | all | 11, 15 |
| 02 | Patients | profile, search, duplicates, audited merge, archive | auth | 6 |
| 03 | Appointments | day/week/month, doctor and room views, statuses, waiting list, recurrence | 02, 06 | 9 |
| 04 | Odontogram | FDI, permanent and primary, surfaces, history, images | 02 | 7 |
| 05 | Treatment plans | phases, teeth, consent, approval, completion | 04, 07 | 8 |
| 06 | Staff | doctors, schedules, breaks, compensation rules | auth | 5 |
| 07 | Services | categories, duration, effective-dated branch prices, material norms | branches | 10 (core in 8) |
| 08 | Finance | invoices, allocations, refunds, cash shifts, expenses | 05, 07 | 11 |
| 09 | Inventory | batches, expiry, ledger, purchasing, transfers | 07 | 12 |
| 10 | Laboratory | orders, status, files, cost | 02, 06 | 13 |
| 11 | CRM | reminders, recall, feedback, consent | 02, 03 | 14 |
| 12 | Documents | private files, consent forms, PDF | 02 | 6 |
| 13 | Analytics | defined KPIs, filters, export | 03, 08, 09 | 15 |
| 14 | Multi-branch | branch scoping, comparison, transfers | built in from Phase 4 | 5 |
| 15 | SaaS | plans, entitlements, lapse behaviour, super admin | auth | 17 |

## 5. Dashboards

A widget appears only if the user holds the permission for its data.

- **Owner:** revenue today and month, cash received, expenses, operating result, new and returning patients, appointments, cancellations, no-shows, outstanding balances, doctor and service ranking, stock alerts, upcoming visits.
- **Doctor:** today's visits, assigned patients, unfinished plans, follow-ups due, lab orders, own activity.
- **Reception:** today's visits, waiting, checked in, free slots, register patient.

## 6. User journeys

- **J1 Reception books a new patient.** Search by phone → no match → new patient (name, phone, birth date) → duplicate warning if similar → doctor → free slot → confirm → confirmation message queued if consented. If the slot was just taken, the server returns a conflict and the nearest free slots are offered without losing the form.
- **J2 Visit day.** Check in → doctor's queue → start visit → alerts and allergies first → odontogram → findings → plan → signed note → complete performed procedures → confirm material usage → draft invoice reaches cashier.
- **J3 Plan approval.** Doctor proposes → patient reviews items, phases, total → consent recorded → approved snapshot stored → later price changes do not alter it.
- **J4 Payment.** Open shift → open invoice → method and amount (balance prefilled) → confirm → allocation, receipt and cash ledger in one transaction.
- **J5 Refund.** Cashier requests with reason → authorised user approves → money returned → invoice balance reopens.
- **J6 Stock receipt.** Purchase order → quantity, batch, expiry, cost → confirm → balance updated.
- **J7 Lab work.** Order with teeth, material, shade, files → status updates → ready → delivered → fitted, or remake with reason.
- **J8 Owner month review.** Period and branch → revenue, cash and operating result with definitions → drill to source records → export.
- **J9 Subscription lapses.** Reminders → grace period → read-only (view, search, export) → renewal restores everything.

## 7. KPI definitions

| KPI | Definition |
|---|---|
| Billed revenue | issued non-void invoice totals minus credit notes, by issue date |
| Cash received | confirmed payments minus completed refunds, by money date |
| Outstanding balance | issued total − live allocations − credit notes |
| Operating result (cash basis) | cash received − expenses (including compensation paid) |
| Service gross margin | billed amount − material cost − lab cost − variable compensation |
| New patient | first completed visit falls in the period |
| Returning patient | completed visit in period and an earlier one |
| Retention (12 months) | of patients seen 13–24 months ago, share seen again in the last 12 months |
| Completion rate | completed ÷ booked appointments whose time has passed |
| Cancellation rate | cancelled ÷ booked |
| No-show rate | no-show ÷ (completed + no-show) |

Revenue, cash and profit are always separate figures and each is labelled with its basis.

## 8. Requirements missing from the brief (added)

Excel import of existing patients; poor-internet behaviour; receipt and PDF printing; fiscal receipt obligations; staff onboarding and help; support access controls; data export when a clinic leaves; guardians for minors; cash shift open/close; credit notes; document numbering; idempotent payments.
