"""Service catalog, dental chart and treatment plans."""
import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from schemas.operations import (ConditionIn, LineIn, PlanDecisionIn, PlanIn, ServiceIn, ToothIn)
from services import audit, patients
from services.access import Principal
from utils.errors import AppError, forbidden, not_found
from utils.sql import insert, must, row, rows, update

ITEM_STEPS = {"planned": {"in_progress", "completed", "cancelled"},
              "in_progress": {"completed", "cancelled"}, "completed": set(), "cancelled": set()}


def list_services(db: Session) -> list[dict]:
    return rows(db, "SELECT * FROM services ORDER BY category NULLS LAST, name")


def save_service(db: Session, principal: Principal, data: ServiceIn,
                 service_id: uuid.UUID | None = None) -> dict:
    if principal.grants["services.manage"] is not None:
        raise forbidden("branch_not_allowed")
    before = must(db, "services", service_id, lock=True) if service_id else None
    try:
        if before:
            saved = update(db, "services", service_id, **data.model_dump())
        else:
            saved = insert(db, "services", principal, **data.model_dump())
    except IntegrityError as error:
        db.rollback()
        raise AppError(409, "name_taken") from error
    if not before or before["price"] != data.price:
        insert(db, "service_prices", principal, service_id=saved["id"], price=data.price,
               user_id=principal.user_id)
    audit.record(db, principal, "service.saved", "service", saved["id"], price=str(data.price))
    db.commit()
    return saved


def price_lines(db: Session, principal: Principal, lines: list[LineIn],
                branch_id: uuid.UUID) -> list[dict]:
    """Server-side prices: the client only chooses the service, quantity and discount."""
    from services.extras import effective_prices
    local = effective_prices(db, principal, branch_id)
    priced = []
    for line in lines:
        service = row(db, "SELECT * FROM services WHERE id = :id AND is_active",
                      id=line.service_id)
        if not service:
            raise AppError(400, "invalid_service")
        price = local.get(service["id"], service["price"])
        gross = price * line.quantity
        if line.discount > gross:
            raise AppError(400, "discount_too_large")
        if line.discount and not principal.covers("finance.approve", branch_id):
            raise forbidden("discount_not_allowed")
        priced.append({"service_id": service["id"], "name": service["name"],
                       "quantity": line.quantity, "unit_price": price,
                       "discount": line.discount, "tooth": line.tooth, "surfaces": line.surfaces,
                       "doctor_id": line.doctor_id, "duration_min": line.duration_min,
                       "amount": gross - line.discount})
    return priced


# ---------- dental chart ----------

def list_conditions(db: Session) -> list[dict]:
    return rows(db, "SELECT id, name, color, marks_missing FROM dental_conditions ORDER BY name")


def add_condition(db: Session, principal: Principal, data: ConditionIn) -> dict:
    if principal.grants["services.manage"] is not None:
        raise forbidden("branch_not_allowed")
    try:
        saved = insert(db, "dental_conditions", principal, **data.model_dump())
    except IntegrityError as error:
        db.rollback()
        raise AppError(409, "name_taken") from error
    audit.record(db, principal, "dental_condition.created", "dental_condition", saved["id"])
    db.commit()
    return saved


def chart(db: Session, principal: Principal, patient_id: uuid.UUID) -> list[dict]:
    patients.get(db, principal, patient_id, "medical.view")
    found = rows(db, """
        SELECT t.id, t.tooth, t.surfaces, t.condition_id, c.name AS condition, c.color,
               c.marks_missing, t.note,
               u.full_name AS author, t.created_at, t.retracted_at, t.retraction_reason
        FROM tooth_records t JOIN dental_conditions c ON c.id = t.condition_id
        JOIN users u ON u.id = t.created_by
        WHERE t.patient_id = :p ORDER BY t.created_at""", p=patient_id)
    audit.record(db, principal, "medical.viewed", "patient", patient_id, part="dental_chart")
    db.commit()
    return found


def add_tooth(db: Session, principal: Principal, patient_id: uuid.UUID, data: ToothIn) -> dict:
    patients.get(db, principal, patient_id, "medical.edit")
    if not row(db, "SELECT 1 FROM dental_conditions WHERE id = :id", id=data.condition_id):
        raise AppError(400, "invalid_condition")
    if data.appointment_id and not row(
            db, "SELECT 1 FROM appointments WHERE id = :a AND patient_id = :p",
            a=data.appointment_id, p=patient_id):
        raise AppError(400, "invalid_appointment")
    saved = insert(db, "tooth_records", principal, patient_id=patient_id,
                   created_by=principal.user_id, **data.model_dump())
    audit.record(db, principal, "medical.tooth_recorded", "patient", patient_id,
                 record_id=str(saved["id"]), tooth=data.tooth)
    db.commit()
    return saved


def retract_tooth(db: Session, principal: Principal, record_id: uuid.UUID, reason: str) -> None:
    record = must(db, "tooth_records", record_id, lock=True)
    patients.get(db, principal, record["patient_id"], "medical.edit")
    if record["retracted_at"]:
        raise not_found()
    db.execute(_now_update("tooth_records", "retracted_at", "retracted_by",
                           ", retraction_reason = :reason"),
               {"id": record_id, "user": principal.user_id, "reason": reason})
    audit.record(db, principal, "medical.tooth_retracted", "patient", record["patient_id"],
                 record_id=str(record_id), reason=reason)
    db.commit()


def _now_update(table: str, at: str, by: str, extra: str = ""):
    from sqlalchemy import text
    return text(f"UPDATE {table} SET {at} = now(), {by} = :user{extra} WHERE id = :id")


# ---------- treatment plans ----------

def plans(db: Session, principal: Principal, patient_id: uuid.UUID) -> list[dict]:
    patients.get(db, principal, patient_id, "medical.view")
    found = rows(db, "SELECT * FROM treatment_plans WHERE patient_id = :p "
                     "ORDER BY created_at DESC", p=patient_id)
    items = rows(db, """SELECT i.* FROM treatment_items i JOIN treatment_plans p ON p.id = i.plan_id
                        WHERE p.patient_id = :p ORDER BY i.created_at""", p=patient_id)
    for plan in found:
        plan["items"] = [{**i, "amount": i["unit_price"] * i["quantity"] - i["discount"],
                          "next_statuses": sorted(ITEM_STEPS[i["status"]])
                          if plan["status"] == "approved" else []}
                         for i in items if i["plan_id"] == plan["id"]]
        live = [i["status"] for i in plan["items"] if i["status"] != "cancelled"]
        plan["progress"] = plan["status"] if plan["status"] != "approved" else \
            "completed" if live and all(x == "completed" for x in live) else \
            "partial" if "completed" in live else \
            "in_progress" if "in_progress" in live else "approved"
        plan["total"] = sum((i["amount"] for i in plan["items"] if i["status"] != "cancelled"), 0)
    audit.record(db, principal, "medical.viewed", "patient", patient_id, part="treatment_plans")
    db.commit()
    return found


def create_plan(db: Session, principal: Principal, patient_id: uuid.UUID, data: PlanIn) -> dict:
    patient = patients.get(db, principal, patient_id, "medical.edit")
    priced = price_lines(db, principal, data.items, patient.branch_id)
    plan = insert(db, "treatment_plans", principal, patient_id=patient_id, title=data.title,
                  created_by=principal.user_id)
    for line in priced:
        if line["doctor_id"] and not row(db, "SELECT 1 FROM users WHERE id = :i",
                                         i=line["doctor_id"]):
            raise AppError(400, "invalid_doctor")
        line.pop("amount")
        insert(db, "treatment_items", principal, plan_id=plan["id"], **line)
    audit.record(db, principal, "plan.created", "treatment_plan", plan["id"])
    db.commit()
    return plan


def decide_plan(db: Session, principal: Principal, plan_id: uuid.UUID,
                data: PlanDecisionIn) -> None:
    """Record the patient's approval (how it was given) or cancel an open plan."""
    plan = must(db, "treatment_plans", plan_id, lock=True)
    patients.get(db, principal, plan["patient_id"], "medical.edit")
    done = row(db, "SELECT 1 FROM treatment_items WHERE plan_id = :p "
                   "AND status IN ('in_progress','completed')", p=plan_id)
    allowed = plan["status"] == "proposed" or (
        plan["status"] == "approved" and data.status == "cancelled" and not done)
    if not allowed:
        raise AppError(409, "invalid_status_change")
    values = {"status": data.status, "approval_note": data.note}
    if data.status == "approved":
        values["approved_by"] = principal.user_id
    update(db, "treatment_plans", plan_id, **values)
    if data.status == "approved":
        from sqlalchemy import text
        db.execute(text("UPDATE treatment_plans SET approved_at = now() WHERE id = :id"),
                   {"id": plan_id})
    audit.record(db, principal, f"plan.{data.status}", "treatment_plan", plan_id, note=data.note)
    db.commit()


def progress_item(db: Session, principal: Principal, item_id: uuid.UUID, status: str) -> None:
    item = must(db, "treatment_items", item_id, lock=True)
    plan = must(db, "treatment_plans", item["plan_id"])
    patients.get(db, principal, plan["patient_id"], "medical.edit")
    if plan["status"] != "approved":
        raise AppError(409, "plan_not_approved")
    if status not in ITEM_STEPS[item["status"]]:
        raise AppError(409, "invalid_status_change")
    update(db, "treatment_items", item_id, status=status)
    if status == "completed":
        db.execute(_now_update("treatment_items", "completed_at", "completed_by"),
                   {"id": item_id, "user": principal.user_id})
    audit.record(db, principal, "treatment.status_changed", "treatment_item", item_id,
                 before=item["status"], after=status)
    db.commit()
