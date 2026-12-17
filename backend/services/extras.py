"""Attachments, branch prices, waitlist, purchasing, follow-ups and two-factor sign-in."""
import secrets
import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from services import audit, patients
from services.access import Principal
from services.finance import require_branch
from services.operations import clinic_today
from utils import totp
from utils.errors import AppError, forbidden, not_found
from utils.security import token_hash, verify_password
from utils.sql import insert, must, row, rows, update, value

MAX_FILE = 5 * 1024 * 1024
CLINIC_QUOTA = 200 * 1024 * 1024  # files live in PostgreSQL until object storage is configured


# ---------- attachments ----------

def sniff(data: bytes) -> str | None:
    """Trust the content, never the client's file name or header."""
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    return None


def add_file(db: Session, principal: Principal, patient_id: uuid.UUID, name: str, category: str,
             data: bytes) -> dict:
    patients.get(db, principal, patient_id, "medical.edit")
    if len(data) > MAX_FILE:
        raise AppError(413, "file_too_large")
    content_type = sniff(data)
    if not content_type:
        raise AppError(415, "file_type_not_allowed")
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"),
               {"k": f"files:{principal.clinic_id}"})
    if value(db, "SELECT COALESCE(SUM(size), 0) FROM attachments") + len(data) > CLINIC_QUOTA:
        raise AppError(409, "storage_full")
    clean = "".join(c for c in name if c.isprintable() and c not in '\\/"<>:|?*').strip()[:200]
    saved = insert(db, "attachments", principal, patient_id=patient_id, category=category,
                   file_name=clean or "file", content_type=content_type, size=len(data),
                   data=data, created_by=principal.user_id)
    audit.record(db, principal, "file.uploaded", "patient", patient_id, file_id=str(saved["id"]))
    db.commit()
    return {"id": saved["id"]}


def list_files(db: Session, principal: Principal, patient_id: uuid.UUID) -> list[dict]:
    patients.get(db, principal, patient_id, "medical.view")
    return rows(db, """SELECT f.id, f.category, f.file_name, f.content_type, f.size, f.created_at,
                              u.full_name AS author
                       FROM attachments f JOIN users u ON u.id = f.created_by
                       WHERE f.patient_id = :p AND f.archived_at IS NULL
                       ORDER BY f.created_at DESC""", p=patient_id)


def read_file(db: Session, principal: Principal, file_id: uuid.UUID) -> dict:
    found = must(db, "attachments", file_id)
    patients.get(db, principal, found["patient_id"], "medical.view")
    if found["archived_at"]:
        raise not_found()
    audit.record(db, principal, "file.downloaded", "patient", found["patient_id"],
                 file_id=str(file_id))
    db.commit()
    return found


def archive_file(db: Session, principal: Principal, file_id: uuid.UUID, reason: str) -> None:
    found = must(db, "attachments", file_id)
    patients.get(db, principal, found["patient_id"], "medical.edit")
    db.execute(text("UPDATE attachments SET archived_at = now(), archived_by = :u, "
                    "archive_reason = :r WHERE id = :i AND archived_at IS NULL"),
               {"u": principal.user_id, "r": reason, "i": file_id})
    audit.record(db, principal, "file.archived", "patient", found["patient_id"], reason=reason)
    db.commit()


# ---------- branch prices ----------

def effective_prices(db: Session, principal: Principal, branch_id: uuid.UUID) -> dict:
    return {r["service_id"]: r["price"] for r in rows(db, """
        SELECT DISTINCT ON (service_id) service_id, price FROM branch_prices
        WHERE branch_id = :b AND valid_from <= :d
        ORDER BY service_id, valid_from DESC, created_at DESC""",
        b=branch_id, d=clinic_today(db, principal))}


def branch_price_list(db: Session, principal: Principal) -> list[dict]:
    return rows(db, """SELECT p.id, p.service_id, s.name AS service, p.branch_id,
                              b.name AS branch, p.price, p.valid_from
                       FROM branch_prices p JOIN services s ON s.id = p.service_id
                       JOIN branches b ON b.id = p.branch_id
                       ORDER BY s.name, b.name, p.valid_from DESC, p.created_at DESC""")


def set_branch_price(db: Session, principal: Principal, data) -> dict:
    require_branch(principal, "services.manage", data.branch_id)
    must(db, "services", data.service_id)
    must(db, "branches", data.branch_id)
    saved = insert(db, "branch_prices", principal, **data.model_dump(),
                   created_by=principal.user_id)
    audit.record(db, principal, "service.branch_price", "service", data.service_id,
                 price=str(data.price), branch_id=str(data.branch_id))
    db.commit()
    return saved


# ---------- waitlist ----------

def waitlist(db: Session, principal: Principal) -> list[dict]:
    allowed = principal.grants["appointments.view"]
    return rows(db, """
        SELECT w.id, w.patient_id, w.branch_id, w.note, w.from_date,
               p.last_name || ' ' || p.first_name AS patient, p.phone
        FROM waitlist w JOIN patients p ON p.id = w.patient_id
        WHERE w.status = 'waiting' AND (:all OR w.branch_id = ANY(:branches))
        ORDER BY w.from_date, w.created_at""",
                all=allowed is None, branches=list(allowed or []))


def add_waiting(db: Session, principal: Principal, data) -> dict:
    require_branch(principal, "appointments.manage", data.branch_id)
    must(db, "branches", data.branch_id)
    patients.get(db, principal, data.patient_id)
    saved = insert(db, "waitlist", principal, **data.model_dump(), created_by=principal.user_id)
    db.commit()
    return saved


def close_waiting(db: Session, principal: Principal, entry_id: uuid.UUID, status: str) -> None:
    entry = must(db, "waitlist", entry_id, lock=True)
    require_branch(principal, "appointments.manage", entry["branch_id"])
    update(db, "waitlist", entry_id, status=status)
    db.commit()


# ---------- purchasing ----------

def suppliers(db: Session) -> list[dict]:
    return rows(db, "SELECT * FROM suppliers ORDER BY name")


def add_supplier(db: Session, principal: Principal, data) -> dict:
    try:
        saved = insert(db, "suppliers", principal, **data.model_dump())
    except IntegrityError as error:
        db.rollback()
        raise AppError(409, "name_taken") from error
    audit.record(db, principal, "supplier.created", "supplier", saved["id"])
    db.commit()
    return saved


def purchase_orders(db: Session, principal: Principal, branch_id: uuid.UUID) -> list[dict]:
    require_branch(principal, "inventory.view", branch_id)
    found = rows(db, """SELECT o.id, o.status, o.created_at, o.received_at, s.name AS supplier
                        FROM purchase_orders o JOIN suppliers s ON s.id = o.supplier_id
                        WHERE o.branch_id = :b ORDER BY o.created_at DESC LIMIT 100""", b=branch_id)
    lines = rows(db, """SELECT l.order_id, i.name, i.unit, l.quantity, l.unit_cost
                        FROM purchase_order_items l JOIN inventory_items i ON i.id = l.item_id
                        WHERE l.order_id = ANY(:ids)""", ids=[o["id"] for o in found])
    for order in found:
        order["items"] = [x for x in lines if x["order_id"] == order["id"]]
        order["total"] = sum((x["quantity"] * x["unit_cost"] for x in order["items"]), Decimal(0))
    return found


def add_order(db: Session, principal: Principal, data) -> dict:
    require_branch(principal, "inventory.manage", data.branch_id)
    must(db, "branches", data.branch_id)
    must(db, "suppliers", data.supplier_id)
    order = insert(db, "purchase_orders", principal, branch_id=data.branch_id,
                   supplier_id=data.supplier_id, created_by=principal.user_id)
    for line in data.items:
        must(db, "inventory_items", line.item_id)
        insert(db, "purchase_order_items", principal, order_id=order["id"], **line.model_dump())
    audit.record(db, principal, "purchase.ordered", "purchase_order", order["id"])
    db.commit()
    return order


def settle_order(db: Session, principal: Principal, order_id: uuid.UUID, status: str,
                 batch: str | None = None, expires_on: date | None = None) -> None:
    order = must(db, "purchase_orders", order_id, lock=True)
    require_branch(principal, "inventory.manage", order["branch_id"])
    if order["status"] != "ordered":  # goods are never received twice
        raise AppError(409, "invalid_status_change")
    if status == "received":
        supplier = must(db, "suppliers", order["supplier_id"])["name"]
        for line in rows(db, "SELECT * FROM purchase_order_items WHERE order_id = :o",
                         o=order_id):
            insert(db, "stock_movements", principal, branch_id=order["branch_id"],
                   item_id=line["item_id"], kind="purchase", quantity=line["quantity"],
                   unit_cost=line["unit_cost"], supplier=supplier, batch=batch,
                   expires_on=expires_on, created_by=principal.user_id)
    update(db, "purchase_orders", order_id, status=status)
    if status == "received":
        db.execute(text("UPDATE purchase_orders SET received_at = now() WHERE id = :i"),
                   {"i": order_id})
    audit.record(db, principal, f"purchase.{status}", "purchase_order", order_id)
    db.commit()


def expiring(db: Session, principal: Principal, branch_id: uuid.UUID) -> list[dict]:
    """Received batches expiring within 90 days (consumption is not tracked per batch)."""
    require_branch(principal, "inventory.view", branch_id)
    return rows(db, """SELECT m.id, i.name, m.batch, m.expires_on, m.quantity, i.unit
                       FROM stock_movements m JOIN inventory_items i ON i.id = m.item_id
                       WHERE m.branch_id = :b AND m.kind = 'purchase'
                         AND m.expires_on <= CAST(:d AS date) + 90
                       ORDER BY m.expires_on LIMIT 50""",
                b=branch_id, d=clinic_today(db, principal))


# ---------- follow-ups ----------

def follow_up(db: Session, principal: Principal, task_id: uuid.UUID, data) -> None:
    """Record a call: what was said, and either a new date or done."""
    task = must(db, "tasks", task_id, lock=True)
    patients.get(db, principal, task["patient_id"])
    if task["done_at"]:
        raise AppError(409, "invalid_status_change")
    update(db, "tasks", task_id, outcome=data.outcome, due_date=data.next_date or task["due_date"])
    if not data.next_date:
        db.execute(text("UPDATE tasks SET done_at = now(), done_by = :u WHERE id = :i"),
                   {"u": principal.user_id, "i": task_id})
    audit.record(db, principal, "task.followed_up", "task", task_id, outcome=data.outcome)
    db.commit()


# ---------- two-factor sign-in ----------

def _own_account(principal: Principal) -> None:
    if "@" not in principal.user.email:  # shared demo account
        raise forbidden("demo_account")


def mfa_setup(db: Session, principal: Principal) -> dict:
    _own_account(principal)
    state = row(db, "SELECT totp_enabled FROM users WHERE id = :i", i=principal.user_id)
    if state["totp_enabled"]:
        raise AppError(409, "mfa_already_enabled")
    secret = totp.new_secret()
    db.execute(text("UPDATE users SET totp_secret = :s WHERE id = :i"),
               {"s": secret, "i": principal.user_id})
    db.commit()
    return {"secret": secret, "uri": totp.uri(secret, principal.user.email)}


def mfa_enable(db: Session, principal: Principal, code: str) -> list[str]:
    _own_account(principal)
    secret = value(db, "SELECT totp_secret FROM users WHERE id = :i", i=principal.user_id)
    if not secret or not totp.verify(secret, code):
        raise AppError(400, "wrong_code")
    codes = [secrets.token_hex(5) for _ in range(8)]  # shown once, stored as hashes
    db.execute(text("UPDATE users SET totp_enabled = true, recovery_hashes = :h WHERE id = :i"),
               {"h": [token_hash(c) for c in codes], "i": principal.user_id})
    audit.record(db, principal, "auth.mfa_enabled", "user", principal.user_id)
    db.commit()
    return codes


def mfa_disable(db: Session, principal: Principal, password: str) -> None:
    if not verify_password(principal.user.password_hash, password):
        raise AppError(400, "wrong_current_password")
    db.execute(text("UPDATE users SET totp_enabled = false, totp_secret = NULL, "
                    "recovery_hashes = '{}' WHERE id = :i"), {"i": principal.user_id})
    audit.record(db, principal, "auth.mfa_disabled", "user", principal.user_id)
    db.commit()


def check_second_factor(db: Session, user_id: uuid.UUID, code: str | None) -> str:
    """Returns 'ok', 'required' or 'wrong'. A recovery code works once."""
    state = row(db, "SELECT totp_enabled, totp_secret, recovery_hashes FROM users "
                    "WHERE id = :i FOR UPDATE", i=user_id)
    if not state["totp_enabled"]:
        return "ok"
    if not code:
        return "required"
    code = code.strip().lower().replace(" ", "")
    if totp.verify(state["totp_secret"], code):
        return "ok"
    used = token_hash(code)
    if used in state["recovery_hashes"]:
        db.execute(text("UPDATE users SET recovery_hashes = array_remove(recovery_hashes, :h) "
                        "WHERE id = :i"), {"h": used, "i": user_id})
        return "ok"
    return "wrong"
