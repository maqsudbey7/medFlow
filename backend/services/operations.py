"""Inventory ledger, laboratory orders, follow-up tasks and reports."""
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from schemas.operations import ItemIn, LabIn, MovementIn, TaskIn
from services import audit, patients
from services.access import Principal
from services.finance import require_branch
from utils.errors import AppError, forbidden
from utils.sql import insert, must, row, rows, update, value

LAB_STEPS = {"ordered": {"in_progress", "received", "cancelled"},
             "in_progress": {"received", "cancelled"}, "received": {"delivered"},
             "delivered": set(), "cancelled": set()}


def _scope(principal: Principal, permission: str) -> dict:
    allowed = principal.grants[permission]
    return {"all": allowed is None, "branches": list(allowed or [])}


def clinic_today(db: Session, principal: Principal) -> date:
    zone = value(db, "SELECT timezone FROM clinics WHERE id = :c", c=principal.clinic_id)
    return datetime.now(ZoneInfo(zone)).date()


# ---------- inventory ----------

def stock(db: Session, principal: Principal, branch_id: uuid.UUID) -> list[dict]:
    require_branch(principal, "inventory.view", branch_id)
    return rows(db, """
        SELECT i.*, COALESCE(SUM(m.quantity), 0) AS quantity,
               COALESCE(SUM(m.quantity), 0) <= i.min_quantity AND i.is_active AS low,
               MIN(m.expires_on) FILTER (WHERE m.kind = 'purchase') AS earliest_expiry
        FROM inventory_items i
        LEFT JOIN stock_movements m ON m.item_id = i.id AND m.branch_id = :b
        GROUP BY i.id ORDER BY i.name""", b=branch_id)


def movements(db: Session, principal: Principal, branch_id: uuid.UUID) -> list[dict]:
    require_branch(principal, "inventory.view", branch_id)
    return rows(db, """
        SELECT m.*, i.name AS item_name, i.unit, u.full_name AS author FROM stock_movements m
        JOIN inventory_items i ON i.id = m.item_id JOIN users u ON u.id = m.created_by
        WHERE m.branch_id = :b ORDER BY m.created_at DESC LIMIT 100""", b=branch_id)


def save_item(db: Session, principal: Principal, data: ItemIn,
              item_id: uuid.UUID | None = None) -> dict:
    if principal.grants["inventory.manage"] is not None:
        raise forbidden("branch_not_allowed")
    if item_id:
        must(db, "inventory_items", item_id, lock=True)
    try:
        saved = update(db, "inventory_items", item_id, **data.model_dump()) if item_id \
            else insert(db, "inventory_items", principal, **data.model_dump())
    except IntegrityError as error:
        db.rollback()
        raise AppError(409, "name_taken") from error
    audit.record(db, principal, "inventory_item.saved", "inventory_item", saved["id"])
    db.commit()
    return saved


def move(db: Session, principal: Principal, data: MovementIn) -> dict:
    permission = "inventory.consume" if data.kind == "consume" \
        and not principal.covers("inventory.manage", data.branch_id) else "inventory.manage"
    if permission not in principal.grants:
        raise forbidden()
    require_branch(principal, permission, data.branch_id)
    must(db, "branches", data.branch_id)
    must(db, "inventory_items", data.item_id, lock=True)  # serialises the balance check
    quantity = -data.quantity if data.kind in ("consume", "writeoff") else data.quantity
    balance = value(db, "SELECT COALESCE(SUM(quantity), 0) FROM stock_movements "
                        "WHERE item_id = :i AND branch_id = :b", i=data.item_id, b=data.branch_id)
    if balance + quantity < 0:
        raise AppError(409, "not_enough_stock", {"available": str(balance)})
    saved = insert(db, "stock_movements", principal,
                   **{**data.model_dump(), "quantity": quantity}, created_by=principal.user_id)
    audit.record(db, principal, f"stock.{data.kind}", "inventory_item", data.item_id,
                 quantity=str(quantity), reason=data.reason)
    db.commit()
    return saved


# ---------- laboratory ----------

def lab_orders(db: Session, principal: Principal) -> list[dict]:
    today = clinic_today(db, principal)
    found = rows(db, """
        SELECT o.*, p.last_name || ' ' || p.first_name AS patient_name FROM lab_orders o
        JOIN patients p ON p.id = o.patient_id
        WHERE (:all OR o.branch_id = ANY(:branches))
        ORDER BY (o.status IN ('delivered','cancelled')), o.due_date LIMIT 200""",
                 **_scope(principal, "lab.view"))
    for order in found:
        order["next_statuses"] = sorted(LAB_STEPS[order["status"]])
        order["late"] = order["status"] in ("ordered", "in_progress") and order["due_date"] < today
    return found


def lab_patients(db: Session, principal: Principal, query: str) -> list[dict]:
    """Just enough to pick a patient: no phone, no medical data."""
    like = "%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    return rows(db, """
        SELECT id, branch_id, card_number, last_name || ' ' || first_name AS name FROM patients
        WHERE archived_at IS NULL AND (:all OR branch_id = ANY(:branches))
          AND (last_name || ' ' || first_name ILIKE :like
               OR first_name || ' ' || last_name ILIKE :like)
        ORDER BY last_name, first_name LIMIT 8""", like=like, **_scope(principal, "lab.manage"))


def add_lab_order(db: Session, principal: Principal, data: LabIn) -> dict:
    require_branch(principal, "lab.manage", data.branch_id)
    must(db, "branches", data.branch_id)
    # Scoped by lab.manage: a technician needs no access to patient records.
    patients.get(db, principal, data.patient_id, "lab.manage")
    saved = insert(db, "lab_orders", principal, **data.model_dump(), created_by=principal.user_id)
    audit.record(db, principal, "lab.ordered", "lab_order", saved["id"])
    db.commit()
    return saved


def lab_status(db: Session, principal: Principal, order_id: uuid.UUID, status: str) -> None:
    order = must(db, "lab_orders", order_id, lock=True)
    require_branch(principal, "lab.manage", order["branch_id"])
    if status not in LAB_STEPS[order["status"]]:
        raise AppError(409, "invalid_status_change")
    update(db, "lab_orders", order_id, status=status)
    audit.record(db, principal, "lab.status_changed", "lab_order", order_id,
                 before=order["status"], after=status)
    db.commit()


# ---------- reminders and follow-ups ----------

def reminders(db: Session, principal: Principal) -> dict:
    """A call list for reception: tomorrow's visits and due follow-ups. Nothing is sent."""
    today = clinic_today(db, principal)
    scope = _scope(principal, "appointments.view")
    visits = rows(db, """
        SELECT a.id, a.patient_id, p.last_name || ' ' || p.first_name AS patient_name, p.phone,
               a.status, to_char(a.starts_at AT TIME ZONE c.timezone, 'HH24:MI') AS start,
               u.full_name AS doctor_name
        FROM appointments a JOIN patients p ON p.id = a.patient_id
        JOIN clinics c ON c.id = a.clinic_id JOIN doctors d ON d.id = a.doctor_id
        JOIN users u ON u.id = d.user_id
        WHERE (a.starts_at AT TIME ZONE c.timezone)::date = :day
          AND a.status IN ('scheduled','confirmed') AND (:all OR a.branch_id = ANY(:branches))
        ORDER BY a.starts_at""", day=today + timedelta(days=1), **scope)
    tasks = rows(db, """
        SELECT t.id, t.patient_id, t.title, t.due_date, p.phone, t.category, t.outcome,
               p.last_name || ' ' || p.first_name AS patient_name
        FROM tasks t JOIN patients p ON p.id = t.patient_id
        WHERE t.done_at IS NULL AND t.due_date <= :until
          AND (:all OR p.branch_id = ANY(:branches)) ORDER BY t.due_date""",
                 until=today + timedelta(days=7), **_scope(principal, "patients.view"))
    return {"tomorrow": visits, "tasks": tasks, "today": today}


def add_task(db: Session, principal: Principal, data: TaskIn) -> dict:
    patients.get(db, principal, data.patient_id)
    saved = insert(db, "tasks", principal, **data.model_dump(), created_by=principal.user_id)
    audit.record(db, principal, "task.created", "task", saved["id"])
    db.commit()
    return saved


def complete_task(db: Session, principal: Principal, task_id: uuid.UUID) -> None:
    task = must(db, "tasks", task_id, lock=True)
    patients.get(db, principal, task["patient_id"])
    if not task["done_at"]:
        update(db, "tasks", task_id, done_by=principal.user_id)
        db.execute(text("UPDATE tasks SET done_at = now() WHERE id = :id"), {"id": task_id})
        audit.record(db, principal, "task.done", "task", task_id)
    db.commit()


# ---------- reports ----------

def report(db: Session, principal: Principal, date_from: date, date_to: date,
           branch_id: uuid.UUID | None) -> dict:
    """Definitions are documented in docs/BUSINESS_RULES.md. Not statutory accounting."""
    if not 0 <= (date_to - date_from).days <= 366:
        raise AppError(400, "invalid_period")
    if branch_id:
        require_branch(principal, "reports.view", branch_id)
    zone = value(db, "SELECT timezone FROM clinics WHERE id = :c", c=principal.clinic_id)
    params = {"tz": zone, "f": date_from, "t": date_to, "one": branch_id,
              **_scope(principal, "reports.view")}

    def period(column: str) -> str:
        return f"({column} AT TIME ZONE :tz)::date BETWEEN :f AND :t"

    def branch(column: str) -> str:
        return (f"(:all OR {column} = ANY(:branches)) "
                f"AND (CAST(:one AS uuid) IS NULL OR {column} = :one)")

    def total(sql: str) -> Decimal:
        return value(db, sql, **params) or Decimal(0)

    invoiced = total(f"SELECT SUM(total) FROM invoices WHERE voided_at IS NULL "
                     f"AND {period('created_at')} AND {branch('branch_id')}")
    received = total(f"SELECT SUM(amount) FROM payments WHERE {period('created_at')} "
                     f"AND {branch('branch_id')}")
    refunded = total(f"SELECT SUM(amount) FROM refunds WHERE {period('created_at')} "
                     f"AND {branch('branch_id')}")
    spent = total(f"SELECT SUM(amount) FROM expenses WHERE reversed_at IS NULL "
                  f"AND {period('created_at')} AND {branch('branch_id')}")
    receivables = total(f"""
        SELECT SUM(i.total
          - (SELECT COALESCE(SUM(amount), 0) FROM payment_allocations a WHERE a.invoice_id = i.id)
          + (SELECT COALESCE(SUM(amount), 0) FROM refunds r WHERE r.invoice_id = i.id))
        FROM invoices i WHERE i.voided_at IS NULL AND {branch('i.branch_id')}""")
    appointments = rows(db, f"SELECT status, COUNT(*) AS count FROM appointments "
                            f"WHERE {period('starts_at')} AND {branch('branch_id')} "
                            f"GROUP BY status ORDER BY status", **params)
    finished = sum(a["count"] for a in appointments if a["status"] in ("completed", "no_show"))
    missed = sum(a["count"] for a in appointments if a["status"] == "no_show")
    services = rows(db, f"""
        SELECT ii.name, SUM(ii.quantity) AS count, SUM(ii.amount) AS amount
        FROM invoice_items ii JOIN invoices i ON i.id = ii.invoice_id
        WHERE i.voided_at IS NULL AND {period('i.created_at')} AND {branch('i.branch_id')}
        GROUP BY ii.name ORDER BY amount DESC LIMIT 15""", **params)
    doctors = rows(db, f"""
        SELECT u.full_name AS name, COUNT(*) AS count,
               SUM(t.unit_price * t.quantity - t.discount) AS amount,
               COALESCE(d.commission_percent, 0) AS percent,
               COALESCE(d.per_procedure, 0) AS per_procedure, COALESCE(d.salary, 0) AS salary,
               ROUND(SUM(t.unit_price * t.quantity - t.discount)
                     * COALESCE(d.commission_percent, 0) / 100
                     + SUM(t.quantity) * COALESCE(d.per_procedure, 0), 2) AS compensation
        FROM treatment_items t JOIN treatment_plans tp ON tp.id = t.plan_id
        JOIN patients p ON p.id = tp.patient_id
        JOIN users u ON u.id = COALESCE(t.doctor_id, t.completed_by)
        LEFT JOIN doctors d ON d.user_id = COALESCE(t.doctor_id, t.completed_by)
        WHERE t.status = 'completed' AND {period('t.completed_at')} AND {branch('p.branch_id')}
        GROUP BY u.full_name, d.commission_percent, d.per_procedure, d.salary ORDER BY amount DESC""", **params)
    return {
        "invoiced": invoiced, "collected": received - refunded, "refunded": refunded,
        "expenses": spent, "cash_result": received - refunded - spent,
        "receivables": receivables,
        "new_patients": value(db, f"SELECT COUNT(*) FROM patients WHERE {period('created_at')} "
                                  f"AND {branch('branch_id')}", **params),
        "no_show_rate": round(100 * missed / finished, 1) if finished else None,
        "lab_costs": total(f"SELECT SUM(cost) FROM lab_orders WHERE status <> 'cancelled' "
                           f"AND {period('created_at')} AND {branch('branch_id')}"),
        "appointments": appointments, "services": services, "doctors": doctors,
    }
