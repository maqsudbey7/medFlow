"""Invoices, payments, refunds, cash shifts and expenses.

Ledger rows are never edited. Balances are always computed from them:
  invoice paid   = allocations to it - refunds taken from it
  unused advance = payment - its allocations - refunds not tied to an invoice
Every money operation locks the patient row, so parallel requests cannot overdraw.
"""
import uuid
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.orm import Session

from schemas.operations import (ExpenseIn, InvoiceIn, PaymentIn, RefundIn, ShiftOpenIn)
from services import audit, patients
from services.access import Principal
from services.clinical import price_lines
from utils.errors import AppError, forbidden, not_found
from utils.sql import insert, must, row, rows, update, value

PAID = """(SELECT COALESCE(SUM(amount), 0) FROM payment_allocations a WHERE a.invoice_id = i.id)
        - (SELECT COALESCE(SUM(amount), 0) FROM refunds r WHERE r.invoice_id = i.id)"""


def require_branch(principal: Principal, permission: str, branch_id: uuid.UUID) -> None:
    if not principal.covers(permission, branch_id):
        raise forbidden("branch_not_allowed")


def _lock_patient(db: Session, principal: Principal, patient_id: uuid.UUID):
    patients.get(db, principal, patient_id, "patients.view")
    db.execute(text("SELECT 1 FROM patients WHERE id = :id FOR NO KEY UPDATE"), {"id": patient_id})


def _open_shift(db: Session, branch_id: uuid.UUID, method: str) -> uuid.UUID | None:
    if method != "cash":
        return None
    shift = row(db, "SELECT id FROM cash_shifts WHERE branch_id = :b AND closed_at IS NULL "
                    "FOR SHARE", b=branch_id)
    if not shift:
        raise AppError(409, "no_open_shift")
    return shift["id"]


def _invoice(db: Session, invoice_id: uuid.UUID, patient_id: uuid.UUID) -> dict:
    found = row(db, f"SELECT i.*, {PAID} AS paid FROM invoices i WHERE i.id = :id "
                    "AND i.patient_id = :p", id=invoice_id, p=patient_id)
    if not found:
        raise not_found()
    if found["voided_at"]:
        raise AppError(409, "invoice_void")
    return found


def _unused(db: Session, payment: dict) -> Decimal:
    return payment["amount"] - value(db, """
        SELECT (SELECT COALESCE(SUM(amount), 0) FROM payment_allocations WHERE payment_id = :id)
             + (SELECT COALESCE(SUM(amount), 0) FROM refunds
                WHERE payment_id = :id AND invoice_id IS NULL)""", id=payment["id"])


# ---------- invoices ----------

def billable(db: Session, principal: Principal, patient_id: uuid.UUID) -> list[dict]:
    """Completed treatment not yet on a live invoice. No clinical notes are exposed."""
    patients.get(db, principal, patient_id)
    return rows(db, """
        SELECT t.id, t.name, t.tooth, t.quantity, t.unit_price, t.discount,
               t.unit_price * t.quantity - t.discount AS amount
        FROM treatment_items t JOIN treatment_plans p ON p.id = t.plan_id
        WHERE p.patient_id = :p AND t.status = 'completed' AND NOT EXISTS (
          SELECT 1 FROM invoice_items ii JOIN invoices i ON i.id = ii.invoice_id
          WHERE ii.treatment_item_id = t.id AND i.voided_at IS NULL)
        ORDER BY t.completed_at""", p=patient_id)


def create_invoice(db: Session, principal: Principal, data: InvoiceIn) -> dict:
    require_branch(principal, "finance.collect", data.branch_id)
    _lock_patient(db, principal, data.patient_id)
    must(db, "branches", data.branch_id)
    lines = [{**line, "treatment_item_id": None}
             for line in price_lines(db, principal, data.lines, data.branch_id)]
    if data.treatment_item_ids:
        available = {i["id"]: i for i in billable(db, principal, data.patient_id)}
        for item_id in set(data.treatment_item_ids):
            if item_id not in available:
                raise AppError(409, "not_billable")
            item = available[item_id]
            service_id = value(db, "SELECT service_id FROM treatment_items WHERE id = :id",
                               id=item_id)
            lines.append({"service_id": service_id, "treatment_item_id": item_id,
                          "name": item["name"], "quantity": item["quantity"],
                          "unit_price": item["unit_price"], "discount": item["discount"],
                          "amount": item["amount"]})
    number = value(db, "UPDATE clinics SET next_invoice_number = next_invoice_number + 1 "
                       "WHERE id = :c RETURNING next_invoice_number - 1", c=principal.clinic_id)
    invoice = insert(db, "invoices", principal, branch_id=data.branch_id,
                     patient_id=data.patient_id, number=number,
                     total=sum((line["amount"] for line in lines), Decimal(0)),
                     created_by=principal.user_id)
    for line in lines:
        for extra in ("tooth", "surfaces", "doctor_id", "duration_min"):
            line.pop(extra, None)
        insert(db, "invoice_items", principal, invoice_id=invoice["id"], **line)
    audit.record(db, principal, "invoice.created", "invoice", invoice["id"],
                 total=str(invoice["total"]))
    db.commit()
    return invoice


def void_invoice(db: Session, principal: Principal, invoice_id: uuid.UUID, reason: str) -> None:
    invoice = must(db, "invoices", invoice_id)
    require_branch(principal, "finance.approve", invoice["branch_id"])
    _lock_patient(db, principal, invoice["patient_id"])
    current = _invoice(db, invoice_id, invoice["patient_id"])
    if current["paid"]:
        raise AppError(409, "invoice_has_payments")
    update(db, "invoices", invoice_id, voided_by=principal.user_id, void_reason=reason)
    db.execute(text("UPDATE invoices SET voided_at = now() WHERE id = :id"), {"id": invoice_id})
    audit.record(db, principal, "invoice.voided", "invoice", invoice_id, reason=reason)
    db.commit()


def account(db: Session, principal: Principal, patient_id: uuid.UUID) -> dict:
    """Everything a cashier needs about one patient."""
    patients.get(db, principal, patient_id)
    allowed = principal.grants["finance.view"]
    scope = {"all": allowed is None, "branches": list(allowed or []), "p": patient_id}
    where = "patient_id = :p AND (:all OR i.branch_id = ANY(:branches))"
    invoices = rows(db, f"SELECT i.*, {PAID} AS paid FROM invoices i WHERE {where} "
                        "ORDER BY i.created_at DESC", **scope)
    lines = rows(db, "SELECT ii.* FROM invoice_items ii JOIN invoices i ON i.id = ii.invoice_id "
                     f"WHERE {where}", **scope)
    for invoice in invoices:
        invoice["items"] = [x for x in lines if x["invoice_id"] == invoice["id"]]
        invoice["due"] = Decimal(0) if invoice["voided_at"] else invoice["total"] - invoice["paid"]
    payments = rows(db, f"SELECT * FROM payments i WHERE {where} ORDER BY created_at DESC",
                    **scope)
    allocations = rows(db, "SELECT a.* FROM payment_allocations a "
                           f"JOIN invoices i ON i.id = a.invoice_id WHERE {where}", **scope)
    refunds = rows(db, "SELECT r.* FROM refunds r JOIN payments i ON i.id = r.payment_id "
                       f"WHERE {where} ORDER BY r.created_at", **scope)
    for payment in payments:
        payment["unused"] = _unused(db, payment)
        payment["refunds"] = [r for r in refunds if r["payment_id"] == payment["id"]]
        # What can still be refunded, by source (null invoice = unused advance).
        sources = {None: payment["unused"]}
        for a in allocations:
            if a["payment_id"] == payment["id"]:
                sources[a["invoice_id"]] = sources.get(a["invoice_id"], 0) + a["amount"]
        for r in payment["refunds"]:
            if r["invoice_id"]:
                sources[r["invoice_id"]] -= r["amount"]
        payment["refundable"] = [{"invoice_id": k, "amount": v} for k, v in sources.items() if v > 0]
    return {"invoices": invoices, "payments": payments,
            "debt": sum((i["due"] for i in invoices), Decimal(0)),
            "advance": sum((p["unused"] for p in payments), Decimal(0))}


# ---------- payments ----------

def pay(db: Session, principal: Principal, data: PaymentIn) -> dict:
    require_branch(principal, "finance.collect", data.branch_id)
    _lock_patient(db, principal, data.patient_id)
    existing = row(db, "SELECT * FROM payments WHERE idempotency_key = :k",
                   k=data.idempotency_key)
    if existing:  # a retried or double-clicked request must not take money twice
        if (existing["patient_id"], existing["amount"]) != (data.patient_id, data.amount):
            raise AppError(409, "idempotency_conflict")
        return existing
    must(db, "branches", data.branch_id)
    due = None
    if data.invoice_id:
        invoice = _invoice(db, data.invoice_id, data.patient_id)
        if invoice["branch_id"] != data.branch_id:
            raise AppError(409, "invoice_other_branch")
        due = invoice["total"] - invoice["paid"]
        if data.amount > due:
            raise AppError(409, "amount_exceeds_due", {"due": str(due)})
    payment = insert(db, "payments", principal, branch_id=data.branch_id,
                     patient_id=data.patient_id, amount=data.amount, method=data.method,
                     shift_id=_open_shift(db, data.branch_id, data.method),
                     idempotency_key=data.idempotency_key, created_by=principal.user_id)
    if data.invoice_id:
        insert(db, "payment_allocations", principal, payment_id=payment["id"],
               invoice_id=data.invoice_id, amount=data.amount)
    audit.record(db, principal, "payment.received", "payment", payment["id"],
                 amount=str(data.amount), method=data.method)
    db.commit()
    return payment


def use_advance(db: Session, principal: Principal, payment_id: uuid.UUID,
                invoice_id: uuid.UUID) -> None:
    payment = must(db, "payments", payment_id)
    require_branch(principal, "finance.collect", payment["branch_id"])
    _lock_patient(db, principal, payment["patient_id"])
    invoice = _invoice(db, invoice_id, payment["patient_id"])
    # Using an advance across branches needs rights in both of them.
    require_branch(principal, "finance.collect", invoice["branch_id"])
    amount = min(_unused(db, payment), invoice["total"] - invoice["paid"])
    if amount <= 0:
        raise AppError(409, "nothing_to_allocate")
    insert(db, "payment_allocations", principal, payment_id=payment_id, invoice_id=invoice_id,
           amount=amount)
    audit.record(db, principal, "payment.advance_used", "payment", payment_id,
                 invoice_id=str(invoice_id), amount=str(amount))
    db.commit()


def refund(db: Session, principal: Principal, data: RefundIn) -> dict:
    payment = must(db, "payments", data.payment_id)
    require_branch(principal, "finance.approve", payment["branch_id"])
    _lock_patient(db, principal, payment["patient_id"])
    if data.invoice_id:
        target = _invoice(db, data.invoice_id, payment["patient_id"])
        require_branch(principal, "finance.approve", target["branch_id"])
        available = value(db, """
            SELECT (SELECT COALESCE(SUM(amount), 0) FROM payment_allocations
                    WHERE payment_id = :p AND invoice_id = :i)
                 - (SELECT COALESCE(SUM(amount), 0) FROM refunds
                    WHERE payment_id = :p AND invoice_id = :i)""",
                          p=data.payment_id, i=data.invoice_id)
    else:
        available = _unused(db, payment)
    if data.amount > available:
        raise AppError(409, "amount_exceeds_paid", {"available": str(available)})
    saved = insert(db, "refunds", principal, branch_id=payment["branch_id"],
                   payment_id=data.payment_id, invoice_id=data.invoice_id, amount=data.amount,
                   method=payment["method"],
                   shift_id=_open_shift(db, payment["branch_id"], payment["method"]),
                   reason=data.reason, created_by=principal.user_id)
    audit.record(db, principal, "payment.refunded", "payment", data.payment_id,
                 amount=str(data.amount), reason=data.reason)
    db.commit()
    return saved


# ---------- cash shifts and expenses ----------

def _expected(db: Session, shift: dict) -> Decimal:
    return shift["opening_amount"] + value(db, """
        SELECT (SELECT COALESCE(SUM(amount), 0) FROM payments WHERE shift_id = :s)
             - (SELECT COALESCE(SUM(amount), 0) FROM refunds WHERE shift_id = :s)
             - (SELECT COALESCE(SUM(amount), 0) FROM expenses
                WHERE shift_id = :s AND reversed_at IS NULL)""", s=shift["id"])


def shifts(db: Session, principal: Principal, branch_id: uuid.UUID) -> list[dict]:
    require_branch(principal, "finance.view", branch_id)
    found = rows(db, """SELECT s.*, u.full_name AS opened_by_name FROM cash_shifts s
                        JOIN users u ON u.id = s.opened_by WHERE s.branch_id = :b
                        ORDER BY s.opened_at DESC LIMIT 30""", b=branch_id)
    for shift in found:
        if not shift["closed_at"]:
            shift["expected_amount"] = _expected(db, shift)
    return found


def open_shift(db: Session, principal: Principal, data: ShiftOpenIn) -> dict:
    require_branch(principal, "finance.collect", data.branch_id)
    must(db, "branches", data.branch_id, lock=False)
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"),
               {"k": f"shift:{data.branch_id}"})
    if row(db, "SELECT 1 FROM cash_shifts WHERE branch_id = :b AND closed_at IS NULL",
           b=data.branch_id):
        raise AppError(409, "shift_already_open")
    shift = insert(db, "cash_shifts", principal, branch_id=data.branch_id,
                   opening_amount=data.opening_amount, opened_by=principal.user_id)
    audit.record(db, principal, "shift.opened", "cash_shift", shift["id"],
                 opening=str(data.opening_amount))
    db.commit()
    return shift


def close_shift(db: Session, principal: Principal, shift_id: uuid.UUID,
                counted: Decimal, reason: str | None = None) -> None:
    shift = must(db, "cash_shifts", shift_id, lock=True)
    require_branch(principal, "finance.collect", shift["branch_id"])
    if shift["closed_at"]:
        raise AppError(409, "shift_closed")
    expected = _expected(db, shift)
    if counted != expected and not reason:
        raise AppError(409, "difference_reason_required", {"difference": str(counted - expected)})
    update(db, "cash_shifts", shift_id, closed_by=principal.user_id, counted_amount=counted,
           expected_amount=expected, difference_reason=reason)
    db.execute(text("UPDATE cash_shifts SET closed_at = now() WHERE id = :id"), {"id": shift_id})
    audit.record(db, principal, "shift.closed", "cash_shift", shift_id,
                 expected=str(expected), counted=str(counted))
    db.commit()


def expenses(db: Session, principal: Principal, branch_id: uuid.UUID) -> list[dict]:
    require_branch(principal, "finance.view", branch_id)
    return rows(db, "SELECT * FROM expenses WHERE branch_id = :b ORDER BY created_at DESC "
                    "LIMIT 100", b=branch_id)


def add_expense(db: Session, principal: Principal, data: ExpenseIn) -> dict:
    require_branch(principal, "finance.collect", data.branch_id)
    must(db, "branches", data.branch_id)
    saved = insert(db, "expenses", principal, **data.model_dump(),
                   shift_id=_open_shift(db, data.branch_id, data.method),
                   created_by=principal.user_id)
    audit.record(db, principal, "expense.created", "expense", saved["id"], amount=str(data.amount))
    db.commit()
    return saved


def reverse_expense(db: Session, principal: Principal, expense_id: uuid.UUID,
                    reason: str) -> None:
    expense = must(db, "expenses", expense_id, lock=True)
    require_branch(principal, "finance.approve", expense["branch_id"])
    if expense["reversed_at"]:
        raise AppError(409, "already_reversed")
    if expense["shift_id"] and must(db, "cash_shifts", expense["shift_id"])["closed_at"]:
        raise AppError(409, "shift_closed")  # a counted shift is never changed afterwards
    update(db, "expenses", expense_id, reversed_by=principal.user_id, reversal_reason=reason)
    db.execute(text("UPDATE expenses SET reversed_at = now() WHERE id = :id"), {"id": expense_id})
    audit.record(db, principal, "expense.reversed", "expense", expense_id, reason=reason)
    db.commit()
