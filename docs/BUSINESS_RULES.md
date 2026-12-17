# MedFlow — Business Rules

## Patients
- BR-P1 A patient belongs to one clinic. The same person at two clinics is two unrelated records.
- BR-P2 Phone is not unique (families share). Duplicates warn; they never block or auto-merge.
- BR-P3 Merge needs two different people; the source stays as a pointer; moved rows are recorded so it can be investigated and reversed.
- BR-P4 Archive hides; nothing is destroyed.

## Appointments
- BR-A1 `scheduled → confirmed → checked_in → waiting → in_progress → completed`; `scheduled|confirmed → cancelled|no_show`; `checked_in|waiting → cancelled`. Reverting needs permission and reason.
- BR-A2 Doctor and room cannot overlap (database exclusion constraint, half-open ranges).
- BR-A3 Booking outside working hours needs an override permission. Overlap cannot be overridden; urgent patients go to the queue.
- BR-A4 Stored in UTC, shown in branch time zone.
- BR-A5 Rescheduling keeps the id, records the old time and recalculates reminders.

## Clinical
- BR-C1 Signed notes and tooth records are never edited; corrections supersede or mark "entered in error" with a reason.
- BR-C2 Existing condition, planned and completed treatment are separate records.
- BR-C3 Nothing planned becomes completed automatically.
- BR-C4 Completing a treatment does not silently change the recorded condition; the doctor confirms.
- BR-C5 The system never proposes diagnosis or treatment. Any future AI output is labelled a suggestion and needs explicit authorisation.
- BR-C6 Occlusal surface only for premolars and molars; incisal only for incisors and canines.

## Plans
- BR-T1 Approval stores a price snapshot.
- BR-T2 Changing an approved plan creates a new version needing approval; completed items carry over.
- BR-T3 Completed work of a cancelled plan stays billable.

## Finance
- BR-F1 Decimal arithmetic, half-up rounding; lines rounded then summed.
- BR-F2 Issued invoices are immutable; correct by void (only without allocations) or credit note.
- BR-F3 Status derives from allocations and credit notes: issued, partially_paid, paid, void.
- BR-F4 A payment may cover several invoices; the remainder is patient advance.
- BR-F5 A refund references a payment, total refunds ≤ payment, needs approval, reverses allocations and reopens balances.
- BR-F6 Cash requires an open shift; closed shifts are immutable.
- BR-F7 A provider payment stays `pending` until the server verifies the callback. Browser redirects prove nothing.
- BR-F8 Discounts above the role limit need approval.
- BR-F9 Money writes require an `Idempotency-Key`.
- BR-F10 Compensation uses the rule effective on the service date and its basis (performed, invoiced, collected). Approved periods are frozen; changes become adjustments.
- BR-F11 Card numbers and CVV are never stored.

## Inventory
- BR-I1 Stock changes only through movements; the balance row is locked in the same transaction and cannot go below zero.
- BR-I2 Service norms prefill usage; a person confirms actual quantity. Missing stock never blocks clinical recording; it creates a "usage not posted" task.
- BR-I3 Earliest-expiry batch is suggested; expired batches can only be written off.
- BR-I4 Transfers leave the source on dispatch and reach the destination on receipt.

## Communication
- BR-N1 Marketing needs opt-in; reminders follow channel preference.
- BR-N2 Every message has a deduplication key.
- BR-N3 No diagnosis or procedure details in SMS or Telegram by default.
- BR-N4 Quiet hours 21:00–08:00 branch time for non-urgent messages.

## Subscription
- BR-S1 trial → active → past_due (grace) → read_only → suspended.
- BR-S2 read_only allows view, search, export; new records are refused. Documentation of already started visits is allowed for 72 hours.
- BR-S3 Suspension needs a documented reason; the owner can still request an export.
- BR-S4 A lapse never deletes medical records.
- BR-S5 Plan limits block creating more, never hide existing data.

## Audit
- BR-L1 Audited: sign-ins, permission changes, patient record views, clinical and financial writes, exports, merges, downloads, support access, suspension.
