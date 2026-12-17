import uuid
from datetime import date

from sqlalchemy import func, or_, select, text, update
from sqlalchemy.orm import Session

from models import Branch, Patient, PatientAllergy
from schemas import AllergyIn, PatientCreate, PatientUpdate
from services import audit
from services.access import Principal
from utils.errors import AppError, forbidden, not_found
from utils.sql import insert, must, rows


def _scoped(principal: Principal, permission: str = "patients.view"):
    statement = select(Patient)
    branches = principal.grants.get(permission, set())
    return statement if branches is None else statement.where(Patient.branch_id.in_(branches))


def get(db: Session, principal: Principal, patient_id: uuid.UUID,
        permission: str = "patients.view", lock: bool = False) -> Patient:
    statement = _scoped(principal, permission).where(Patient.id == patient_id)
    if lock:
        statement = statement.with_for_update()
    patient = db.scalar(statement)
    if not patient:  # same answer for "missing" and "not yours"
        raise not_found()
    return patient


def search(db: Session, principal: Principal, query: str, archived: bool, page: int,
           page_size: int, branch_id: uuid.UUID | None = None, registered_from: date | None = None,
           sort: str = "name") -> tuple[list[Patient], int]:
    statement = _scoped(principal).where(
        Patient.archived_at.is_not(None) if archived else Patient.archived_at.is_(None))
    query = query.strip()
    if query:
        like = "%" + query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        conditions = [(Patient.last_name + " " + Patient.first_name).ilike(like),
                      (Patient.first_name + " " + Patient.last_name).ilike(like)]
        digits = "".join(c for c in query if c in "0123456789")
        if digits and not any(c.isalpha() for c in query):
            if len(digits) >= 4:
                conditions.append(Patient.phone.like(f"%{digits}%"))
            if len(digits) <= 9:
                conditions.append(Patient.card_number == int(digits))
        statement = statement.where(or_(*conditions))
    if branch_id:
        statement = statement.where(Patient.branch_id == branch_id)
    if registered_from:
        statement = statement.where(Patient.created_at >= registered_from)
    total = db.scalar(select(func.count()).select_from(statement.subquery()))
    order = {"name": [Patient.last_name, Patient.first_name], "new": [Patient.created_at.desc()],
             "card": [Patient.card_number]}[sort]
    items = db.scalars(statement.order_by(*order, Patient.id)
                       .limit(page_size).offset((page - 1) * page_size)).all()
    return list(items), total


def with_activity(db: Session, principal: Principal, items: list[Patient]) -> list[dict]:
    """Last and next visit, and the unpaid balance, for the patients on one page."""
    out = {p.id: {c.name: getattr(p, c.name) for c in Patient.__table__.columns} for p in items}
    if not out:
        return []
    ids = list(out)
    if "appointments.view" in principal.grants:
        for row in rows(db, """
                SELECT a.patient_id,
                  MAX((a.starts_at AT TIME ZONE c.timezone)::date)
                    FILTER (WHERE a.status = 'completed') AS last_visit,
                  MIN(to_char(a.starts_at AT TIME ZONE c.timezone, 'YYYY-MM-DD HH24:MI'))
                    FILTER (WHERE a.starts_at >= now() AND a.status IN ('scheduled','confirmed'))
                    AS next_visit
                FROM appointments a JOIN clinics c ON c.id = a.clinic_id
                WHERE a.patient_id = ANY(:ids) GROUP BY a.patient_id""", ids=ids):
            out[row.pop("patient_id")].update(row)
    if "finance.view" in principal.grants:
        allowed = principal.grants["finance.view"]
        for item in out.values():
            item["balance"] = 0
        for row in rows(db, """
                SELECT i.patient_id, SUM(i.total
                  - (SELECT COALESCE(SUM(amount), 0) FROM payment_allocations a
                     WHERE a.invoice_id = i.id)
                  + (SELECT COALESCE(SUM(amount), 0) FROM refunds r WHERE r.invoice_id = i.id))
                  AS balance
                FROM invoices i WHERE i.voided_at IS NULL AND i.patient_id = ANY(:ids)
                  AND (:all OR i.branch_id = ANY(:branches)) GROUP BY i.patient_id""",
                        ids=ids, all=allowed is None, branches=list(allowed or [])):
            out[row["patient_id"]]["balance"] = row["balance"]
    return list(out.values())


# ---------- medical record entries and consents (append-only, retract with a reason) ----------

def entries(db: Session, principal: Principal, patient_id: uuid.UUID) -> list[dict]:
    get(db, principal, patient_id, "medical.view")
    found = rows(db, """SELECT e.id, e.kind, e.title, e.details, e.created_at, e.retracted_at,
                               e.retraction_reason, u.full_name AS author
                        FROM medical_entries e JOIN users u ON u.id = e.created_by
                        WHERE e.patient_id = :p ORDER BY e.created_at DESC""", p=patient_id)
    audit.record(db, principal, "medical.viewed", "patient", patient_id, part="record")
    db.commit()
    return found


def add_entry(db: Session, principal: Principal, patient_id: uuid.UUID, data) -> dict:
    get(db, principal, patient_id, "medical.edit")
    saved = insert(db, "medical_entries", principal, patient_id=patient_id,
                   created_by=principal.user_id, **data.model_dump())
    audit.record(db, principal, "medical.entry_added", "patient", patient_id,
                 entry_id=str(saved["id"]), kind=data.kind)
    db.commit()
    return saved


def consents(db: Session, principal: Principal, patient_id: uuid.UUID) -> list[dict]:
    get(db, principal, patient_id)
    return rows(db, """SELECT c.id, c.kind, c.method, c.note, c.created_at, c.revoked_at,
                              c.revocation_reason, u.full_name AS author
                       FROM patient_consents c JOIN users u ON u.id = c.created_by
                       WHERE c.patient_id = :p ORDER BY c.created_at DESC""", p=patient_id)


def add_consent(db: Session, principal: Principal, patient_id: uuid.UUID, data) -> dict:
    get(db, principal, patient_id, "patients.edit")
    saved = insert(db, "patient_consents", principal, patient_id=patient_id,
                   created_by=principal.user_id, **data.model_dump())
    audit.record(db, principal, "consent.recorded", "patient", patient_id, kind=data.kind,
                 method=data.method)
    db.commit()
    return saved


def withdraw(db: Session, principal: Principal, table: str, row_id: uuid.UUID, reason: str):
    """table is one of two constants chosen by the router, never by the client."""
    at, by, why, permission, action = {
        "medical_entries": ("retracted_at", "retracted_by", "retraction_reason", "medical.edit",
                            "medical.entry_retracted"),
        "patient_consents": ("revoked_at", "revoked_by", "revocation_reason", "patients.edit",
                             "consent.revoked"),
    }[table]
    record = must(db, table, row_id, lock=True)
    get(db, principal, record["patient_id"], permission)
    if record[at]:
        raise not_found()
    db.execute(text(f"UPDATE {table} SET {at} = now(), {by} = :u, {why} = :r WHERE id = :id"),
               {"u": principal.user_id, "r": reason, "id": row_id})
    audit.record(db, principal, action, "patient", record["patient_id"], reason=reason)
    db.commit()


def activity(db: Session, principal: Principal, patient_id: uuid.UUID) -> list[dict]:
    get(db, principal, patient_id, "audit.view")
    return rows(db, """SELECT l.id, l.action, l.created_at, u.full_name AS user_name
                       FROM audit_logs l LEFT JOIN users u ON u.id = l.user_id
                       WHERE l.entity_id = :p ORDER BY l.created_at DESC LIMIT 100""", p=patient_id)


def _check_branch(db: Session, principal: Principal, permission: str, branch_id: uuid.UUID):
    if not principal.covers(permission, branch_id):
        raise forbidden("branch_not_allowed")
    branch = db.get(Branch, branch_id)  # RLS hides other clinics' branches
    if not branch or not branch.is_active:
        raise AppError(400, "invalid_branch")


def _duplicates(db: Session, data: PatientCreate) -> list[Patient]:
    conditions = [Patient.phone == data.phone]
    if data.birth_date:
        conditions.append(
            (func.lower(Patient.last_name) == data.last_name.lower())
            & (func.lower(Patient.first_name) == data.first_name.lower())
            & (Patient.birth_date == data.birth_date))
    return list(db.scalars(select(Patient).where(or_(*conditions)).limit(10)))


def create(db: Session, principal: Principal, data: PatientCreate) -> Patient:
    _check_branch(db, principal, "patients.create", data.branch_id)
    if not data.confirm_duplicate:
        # Serialise registrations per clinic so two parallel requests cannot both pass.
        db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"),
                   {"k": f"patient:{principal.clinic_id}"})
        matches = _duplicates(db, data)
        if matches:
            visible = [p for p in matches if principal.has("patients.view", p.branch_id)]
            raise AppError(409, "possible_duplicate", {
                "candidates": [{"id": str(p.id), "card_number": p.card_number,
                                "name": f"{p.last_name} {p.first_name}"} for p in visible],
                "hidden_matches": len(matches) - len(visible)})
    # Row lock on the clinic makes card numbers unique and sequential.
    number = db.execute(text(
        "UPDATE clinics SET next_card_number = next_card_number + 1 WHERE id = :c "
        "RETURNING next_card_number - 1"), {"c": principal.clinic_id}).scalar_one()
    patient = Patient(id=uuid.uuid4(), clinic_id=principal.clinic_id, card_number=number,
                      created_by=principal.user_id,
                      **data.model_dump(exclude={"confirm_duplicate"}))
    db.add(patient)
    db.flush()
    audit.record(db, principal, "patient.created", "patient", patient.id,
                 duplicate_confirmed=data.confirm_duplicate)
    db.commit()
    db.refresh(patient)
    return patient


def _check_version(patient: Patient, version: int) -> None:
    if patient.version != version:
        raise AppError(409, "version_conflict")


def edit(db: Session, principal: Principal, patient_id: uuid.UUID, data: PatientUpdate) -> Patient:
    patient = get(db, principal, patient_id, "patients.edit", lock=True)
    _check_version(patient, data.version)
    if data.branch_id != patient.branch_id:
        _check_branch(db, principal, "patients.edit", data.branch_id)
    changes = {}
    for field, value in data.model_dump(exclude={"version"}).items():
        old = getattr(patient, field)
        if old != value:
            changes[field] = [None if old is None else str(old),
                              None if value is None else str(value)]
            setattr(patient, field, value)
    if changes:
        patient.version += 1
        patient.updated_at = func.now()
        audit.record(db, principal, "patient.updated", "patient", patient.id, changes=changes)
    db.commit()
    db.refresh(patient)
    return patient


def set_archived(db: Session, principal: Principal, patient_id: uuid.UUID, archived: bool,
                 version: int) -> Patient:
    patient = get(db, principal, patient_id, "patients.archive", lock=True)
    _check_version(patient, version)
    patient.archived_at = func.now() if archived else None
    patient.version += 1
    patient.updated_at = func.now()
    audit.record(db, principal, "patient.archived" if archived else "patient.restored",
                 "patient", patient.id)
    db.commit()
    db.refresh(patient)
    return patient


def list_allergies(db: Session, principal: Principal, patient_id: uuid.UUID):
    patient = get(db, principal, patient_id, "medical.view")
    rows = db.scalars(select(PatientAllergy).where(PatientAllergy.patient_id == patient.id)
                      .order_by(PatientAllergy.created_at)).all()
    audit.record(db, principal, "medical.viewed", "patient", patient.id)
    db.commit()
    return rows


def add_allergy(db: Session, principal: Principal, patient_id: uuid.UUID, data: AllergyIn):
    patient = get(db, principal, patient_id, "medical.edit")
    allergy = PatientAllergy(id=uuid.uuid4(), clinic_id=principal.clinic_id,
                             patient_id=patient.id, created_by=principal.user_id,
                             **data.model_dump())
    db.add(allergy)
    audit.record(db, principal, "medical.allergy_added", "patient", patient.id,
                 allergy_id=str(allergy.id))
    db.commit()
    db.refresh(allergy)
    return allergy


def retract_allergy(db: Session, principal: Principal, patient_id: uuid.UUID,
                    allergy_id: uuid.UUID, reason: str):
    """Corrections never delete: the original entry stays with who, when and why."""
    patient = get(db, principal, patient_id, "medical.edit")
    done = db.execute(update(PatientAllergy).where(
        PatientAllergy.id == allergy_id, PatientAllergy.patient_id == patient.id,
        PatientAllergy.retracted_at.is_(None),
    ).values(retracted_at=func.now(), retracted_by=principal.user_id, retraction_reason=reason))
    if done.rowcount != 1:
        raise not_found()
    audit.record(db, principal, "medical.allergy_retracted", "patient", patient.id,
                 allergy_id=str(allergy_id), reason=reason)
    db.commit()
    return db.get(PatientAllergy, allergy_id, populate_existing=True)
