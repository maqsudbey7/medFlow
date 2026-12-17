"""Doctors, rooms, working hours and appointments.

All times cross the API as clinic wall-clock time; the database stores timestamptz.
Overlaps are rejected by database constraints (see migration 0002), never by a prior read.
"""
import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import (Appointment, AppointmentHistory, Branch, Clinic, Doctor, DoctorSchedule,
                    DoctorTimeOff, Patient, Room, User)
from schemas import (AppointmentCreate, AppointmentOut, DoctorIn, DoctorOut, HistoryOut,
                     RescheduleIn, RoomIn, ScheduleIn, SlotIn, StatusIn, TimeOffIn, TimeOffOut)
from services import audit, patients
from services.access import Principal
from utils.errors import AppError, forbidden, not_found

TRANSITIONS = {
    "scheduled": {"confirmed", "arrived", "cancelled", "no_show"},
    "confirmed": {"arrived", "cancelled", "no_show"},
    "arrived": {"in_progress", "cancelled"},
    "in_progress": {"completed"},
    "no_show": {"arrived"},  # the patient turned up late, or it was marked by mistake
    "completed": set(),
    "cancelled": set(),
}
RESCHEDULABLE = {"scheduled", "confirmed"}
FREE_STATUSES = ("cancelled", "no_show")
CONFLICTS = {
    "appointments_doctor_overlap": "doctor_busy",
    "appointments_room_overlap": "room_busy",
    "appointments_patient_overlap": "patient_busy",
}
MAX_RANGE_DAYS = 42


def _zone(db: Session, principal: Principal) -> ZoneInfo:
    return ZoneInfo(db.get(Clinic, principal.clinic_id).timezone)


def _fmt(value: datetime, zone: ZoneInfo) -> str:
    return value.astimezone(zone).strftime("%Y-%m-%dT%H:%M")


def _branch(db: Session, principal: Principal, permission: str, branch_id: uuid.UUID) -> None:
    if not principal.covers(permission, branch_id):
        raise forbidden("branch_not_allowed")
    branch = db.get(Branch, branch_id)
    if not branch or not branch.is_active:
        raise AppError(400, "invalid_branch")


def _clinic_wide(principal: Principal, permission: str) -> None:
    if principal.grants[permission] is not None:
        raise forbidden("branch_not_allowed")


# ---------- doctors, rooms, hours ----------

def list_doctors(db: Session) -> list[DoctorOut]:
    branches: dict[uuid.UUID, set[uuid.UUID]] = {}
    for doctor_id, branch_id in db.execute(
            select(DoctorSchedule.doctor_id, DoctorSchedule.branch_id)):
        branches.setdefault(doctor_id, set()).add(branch_id)
    rows = db.execute(select(Doctor, User.full_name, User.is_active)
                      .join(User, User.id == Doctor.user_id).order_by(User.full_name))
    return [DoctorOut(id=d.id, user_id=d.user_id, full_name=name, specialty=d.specialty,
                      default_duration_min=d.default_duration_min, buffer_min=d.buffer_min,
                      commission_percent=float(d.commission_percent),
                      salary=float(d.salary), per_procedure=float(d.per_procedure),
                      is_active=d.is_active and user_active,
                      branch_ids=sorted(branches.get(d.id, set())))
            for d, name, user_active in rows]


def save_doctor(db: Session, principal: Principal, data: DoctorIn,
                doctor_id: uuid.UUID | None = None) -> DoctorOut:
    _clinic_wide(principal, "schedule.manage")
    if not db.get(User, data.user_id):
        raise AppError(400, "invalid_user")
    if doctor_id:
        doctor = db.get(Doctor, doctor_id)
        if not doctor:
            raise not_found()
        if doctor.user_id != data.user_id:
            raise AppError(400, "invalid_user")
        for name, value in data.model_dump().items():
            setattr(doctor, name, value)
    else:
        doctor = Doctor(id=uuid.uuid4(), clinic_id=principal.clinic_id, **data.model_dump())
        db.add(doctor)
    try:
        db.flush()
    except IntegrityError as error:
        db.rollback()
        raise AppError(409, "doctor_exists") from error
    audit.record(db, principal, "doctor.updated" if doctor_id else "doctor.created",
                 "doctor", doctor.id)
    db.commit()
    return next(d for d in list_doctors(db) if d.id == doctor.id)


def list_rooms(db: Session, principal: Principal) -> list[Room]:
    statement = select(Room).order_by(Room.name)
    allowed = principal.grants["appointments.view"]
    if allowed is not None:
        statement = statement.where(Room.branch_id.in_(allowed))
    return list(db.scalars(statement))


def save_room(db: Session, principal: Principal, data: RoomIn,
              room_id: uuid.UUID | None = None) -> Room:
    _branch(db, principal, "schedule.manage", data.branch_id)
    if room_id:
        room = db.get(Room, room_id)
        if not room or room.branch_id != data.branch_id:
            raise not_found()
        room.name, room.is_active = data.name, data.is_active
    else:
        room = Room(id=uuid.uuid4(), clinic_id=principal.clinic_id, **data.model_dump())
        db.add(room)
    try:
        db.flush()
    except IntegrityError as error:
        db.rollback()
        raise AppError(409, "room_name_taken") from error
    audit.record(db, principal, "room.updated" if room_id else "room.created", "room", room.id)
    db.commit()
    return room


def get_schedule(db: Session, principal: Principal, doctor_id: uuid.UUID, branch_id: uuid.UUID):
    if not principal.covers("appointments.view", branch_id):
        raise forbidden("branch_not_allowed")
    return list(db.scalars(select(DoctorSchedule).where(
        DoctorSchedule.doctor_id == doctor_id, DoctorSchedule.branch_id == branch_id,
    ).order_by(DoctorSchedule.weekday, DoctorSchedule.start_time)))


def _lock_doctor(db: Session, doctor_id: uuid.UUID) -> Doctor:
    """Serialises bookings and schedule changes of one doctor."""
    doctor = db.get(Doctor, doctor_id, with_for_update=True)
    if not doctor:
        raise AppError(400, "invalid_doctor")
    return doctor


def set_schedule(db: Session, principal: Principal, doctor_id: uuid.UUID, data: ScheduleIn):
    """Replace one doctor's weekly hours in one branch."""
    _branch(db, principal, "schedule.manage", data.branch_id)
    _lock_doctor(db, doctor_id)
    elsewhere = db.scalars(select(DoctorSchedule).where(
        DoctorSchedule.doctor_id == doctor_id, DoctorSchedule.branch_id != data.branch_id)).all()
    wanted = sorted(data.intervals, key=lambda i: (i.weekday, i.start_time))
    for index, item in enumerate(wanted):
        others = [*wanted[index + 1:], *elsewhere]
        if any(o.weekday == item.weekday and o.start_time < item.end_time
               and item.start_time < o.end_time for o in others):
            raise AppError(400, "schedule_overlap", {"weekday": item.weekday})
    db.execute(delete(DoctorSchedule).where(DoctorSchedule.doctor_id == doctor_id,
                                            DoctorSchedule.branch_id == data.branch_id))
    db.add_all(DoctorSchedule(clinic_id=principal.clinic_id, doctor_id=doctor_id,
                              branch_id=data.branch_id, **i.model_dump()) for i in wanted)
    audit.record(db, principal, "doctor.schedule_changed", "doctor", doctor_id,
                 branch_id=str(data.branch_id),
                 intervals=[[i.weekday, str(i.start_time), str(i.end_time)] for i in wanted])
    db.commit()
    return get_schedule(db, principal, doctor_id, data.branch_id)


def _time_off_out(item: DoctorTimeOff, zone: ZoneInfo, affected: int = 0) -> TimeOffOut:
    return TimeOffOut(id=item.id, starts_at=_fmt(item.starts_at, zone),
                      ends_at=_fmt(item.ends_at, zone), reason=item.reason,
                      affected_appointments=affected)


def list_time_off(db: Session, principal: Principal, doctor_id: uuid.UUID):
    zone = _zone(db, principal)
    rows = db.scalars(select(DoctorTimeOff).where(
        DoctorTimeOff.doctor_id == doctor_id, DoctorTimeOff.cancelled_at.is_(None),
        DoctorTimeOff.ends_at > func.now()).order_by(DoctorTimeOff.starts_at))
    return [_time_off_out(r, zone) for r in rows]


def add_time_off(db: Session, principal: Principal, doctor_id: uuid.UUID, data: TimeOffIn):
    _clinic_wide(principal, "schedule.manage")
    _lock_doctor(db, doctor_id)
    zone = _zone(db, principal)
    start, end = data.starts_at.replace(tzinfo=zone), data.ends_at.replace(tzinfo=zone)
    if end <= start:
        raise AppError(400, "invalid_period")
    item = DoctorTimeOff(id=uuid.uuid4(), clinic_id=principal.clinic_id, doctor_id=doctor_id,
                         starts_at=start, ends_at=end, reason=data.reason)
    db.add(item)
    # Existing bookings are not cancelled silently; staff are told how many to move.
    affected = db.scalar(select(func.count()).select_from(Appointment).where(
        Appointment.doctor_id == doctor_id, Appointment.status.in_(RESCHEDULABLE),
        Appointment.starts_at < end, Appointment.ends_at > start))
    audit.record(db, principal, "doctor.time_off_added", "doctor", doctor_id,
                 time_off_id=str(item.id))
    db.commit()
    return _time_off_out(item, zone, affected)


def cancel_time_off(db: Session, principal: Principal, time_off_id: uuid.UUID) -> None:
    _clinic_wide(principal, "schedule.manage")
    item = db.get(DoctorTimeOff, time_off_id)
    if not item or item.cancelled_at:
        raise not_found()
    item.cancelled_at = func.now()
    audit.record(db, principal, "doctor.time_off_cancelled", "doctor", item.doctor_id,
                 time_off_id=str(item.id))
    db.commit()


# ---------- appointments ----------

def _place(db: Session, principal: Principal, appointment: Appointment, slot: SlotIn) -> None:
    """Validate a requested slot and write it onto the appointment (not yet flushed)."""
    zone = _zone(db, principal)
    start_local = slot.starts_at
    end_local = start_local + timedelta(minutes=slot.duration_min)
    if start_local.date() < datetime.now(zone).date():
        raise AppError(400, "in_the_past")
    if end_local.date() != start_local.date():
        raise AppError(400, "crosses_midnight")

    doctor = _lock_doctor(db, slot.doctor_id)
    if not doctor.is_active or not db.get(User, doctor.user_id).is_active:
        raise AppError(400, "invalid_doctor")
    if slot.room_id:
        room = db.get(Room, slot.room_id)
        if not room or not room.is_active or room.branch_id != appointment.branch_id:
            raise AppError(400, "invalid_room")

    start = start_local.replace(tzinfo=zone)
    end = end_local.replace(tzinfo=zone)
    within_hours = db.scalar(select(func.count()).select_from(DoctorSchedule).where(
        DoctorSchedule.doctor_id == doctor.id, DoctorSchedule.branch_id == appointment.branch_id,
        DoctorSchedule.weekday == start_local.weekday(),
        DoctorSchedule.start_time <= start_local.time(),
        DoctorSchedule.end_time >= end_local.time()))
    away = db.scalar(select(func.count()).select_from(DoctorTimeOff).where(
        DoctorTimeOff.doctor_id == doctor.id, DoctorTimeOff.cancelled_at.is_(None),
        DoctorTimeOff.starts_at < end, DoctorTimeOff.ends_at > start))
    if away or not within_hours:
        code = "doctor_away" if away else "outside_working_hours"
        if not slot.override_hours or not principal.covers("schedule.manage",
                                                          appointment.branch_id):
            raise AppError(409, code, {
                "can_override": principal.covers("schedule.manage", appointment.branch_id)})
        audit.record(db, principal, "appointment.hours_overridden", "appointment",
                     appointment.id, rule=code)

    appointment.doctor_id = doctor.id
    appointment.room_id = slot.room_id
    appointment.starts_at = start
    appointment.ends_at = end
    appointment.blocked_until = end + timedelta(minutes=doctor.buffer_min)


def _flush(db: Session) -> None:
    try:
        db.flush()
    except IntegrityError as error:
        db.rollback()
        name = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
        if name in CONFLICTS:
            raise AppError(409, CONFLICTS[name]) from error
        raise


def _log(db: Session, principal: Principal, appointment: Appointment, reason: str | None = None):
    db.add(AppointmentHistory(id=uuid.uuid4(), clinic_id=principal.clinic_id,
                              appointment_id=appointment.id, status=appointment.status,
                              starts_at=appointment.starts_at, reason=reason,
                              user_id=principal.user_id))


def _query():
    return (select(Appointment, Patient, User.full_name)
            .join(Patient, Patient.id == Appointment.patient_id)
            .join(Doctor, Doctor.id == Appointment.doctor_id)
            .join(User, User.id == Doctor.user_id))


def _out(row, zone: ZoneInfo) -> AppointmentOut:
    a, p, doctor_name = row
    start = a.starts_at.astimezone(zone)
    return AppointmentOut(
        id=a.id, branch_id=a.branch_id, patient_id=p.id,
        patient_name=f"{p.last_name} {p.first_name}", patient_card=p.card_number,
        patient_phone=p.phone, doctor_id=a.doctor_id, doctor_name=doctor_name,
        room_id=a.room_id, date=start.date(), start=start.strftime("%H:%M"),
        end=a.ends_at.astimezone(zone).strftime("%H:%M"), status=a.status, note=a.note,
        cancel_reason=a.cancel_reason, version=a.version,
        next_statuses=sorted(TRANSITIONS[a.status]), can_reschedule=a.status in RESCHEDULABLE)


def _one(db: Session, principal: Principal, appointment_id: uuid.UUID) -> AppointmentOut:
    row = db.execute(_query().where(Appointment.id == appointment_id)).one()
    return _out(row, _zone(db, principal))


def list_appointments(db: Session, principal: Principal, date_from: date, date_to: date,
                      branch_id: uuid.UUID | None, doctor_id: uuid.UUID | None,
                      patient_id: uuid.UUID | None) -> list[AppointmentOut]:
    zone = _zone(db, principal)
    statement = _query()
    if patient_id:  # full history of one patient, no date window
        patients.get(db, principal, patient_id)
        statement = statement.where(Appointment.patient_id == patient_id)
    else:
        if not 0 <= (date_to - date_from).days < MAX_RANGE_DAYS:
            raise AppError(400, "invalid_period")
        statement = statement.where(
            Appointment.starts_at >= datetime.combine(date_from, datetime.min.time(), zone),
            Appointment.starts_at < datetime.combine(date_to + timedelta(days=1),
                                                     datetime.min.time(), zone))
    allowed = principal.grants["appointments.view"]
    if allowed is not None:
        statement = statement.where(Appointment.branch_id.in_(allowed))
    if branch_id:
        statement = statement.where(Appointment.branch_id == branch_id)
    if doctor_id:
        statement = statement.where(Appointment.doctor_id == doctor_id)
    rows = db.execute(statement.order_by(Appointment.starts_at, Appointment.id).limit(2000))
    return [_out(row, zone) for row in rows]


def create(db: Session, principal: Principal, data: AppointmentCreate) -> AppointmentOut:
    appointment = _book(db, principal, data)
    db.commit()
    return _one(db, principal, appointment.id)


def create_series(db: Session, principal: Principal, data) -> list[AppointmentOut]:
    """Books every visit or none; the failing date is named."""
    series_id = uuid.uuid4()
    ids = []
    for index in range(data.count):
        starts = data.starts_at + timedelta(weeks=data.every_weeks * index)
        single = AppointmentCreate(**{
            **data.model_dump(exclude={"every_weeks", "count"}), "starts_at": starts})
        try:
            ids.append(_book(db, principal, single, series_id).id)
        except AppError as error:
            db.rollback()
            error.details = {**error.details, "date": starts.date().isoformat()}
            raise
    db.commit()
    return [_one(db, principal, i) for i in ids]


def _book(db: Session, principal: Principal, data: AppointmentCreate,
          series_id: uuid.UUID | None = None) -> Appointment:
    _branch(db, principal, "appointments.manage", data.branch_id)
    patient = patients.get(db, principal, data.patient_id)
    if patient.archived_at:
        raise AppError(400, "patient_archived")
    appointment = Appointment(id=uuid.uuid4(), clinic_id=principal.clinic_id,
                              branch_id=data.branch_id, patient_id=patient.id, status="scheduled",
                              note=data.note, created_by=principal.user_id, series_id=series_id)
    _place(db, principal, appointment, data)
    db.add(appointment)
    _flush(db)
    _log(db, principal, appointment)
    audit.record(db, principal, "appointment.created", "appointment", appointment.id)
    return appointment


def _locked(db: Session, principal: Principal, appointment_id: uuid.UUID,
            version: int) -> Appointment:
    appointment = db.get(Appointment, appointment_id, with_for_update=True)
    if not appointment or not principal.covers("appointments.manage", appointment.branch_id):
        raise not_found()
    if appointment.version != version:
        raise AppError(409, "version_conflict")
    return appointment


def reschedule(db: Session, principal: Principal, appointment_id: uuid.UUID,
               data: RescheduleIn) -> AppointmentOut:
    appointment = _locked(db, principal, appointment_id, data.version)
    if appointment.status not in RESCHEDULABLE:
        raise AppError(409, "invalid_status_change")
    before = appointment.starts_at.isoformat()
    with db.no_autoflush:  # flush once, when the new slot is complete
        _place(db, principal, appointment, data)
    appointment.status = "scheduled"  # an earlier confirmation was for the old time
    appointment.version += 1
    _flush(db)
    _log(db, principal, appointment)
    audit.record(db, principal, "appointment.rescheduled", "appointment", appointment.id,
                 before=before, after=appointment.starts_at.isoformat())
    db.commit()
    return _one(db, principal, appointment.id)


def change_status(db: Session, principal: Principal, appointment_id: uuid.UUID,
                  data: StatusIn) -> AppointmentOut:
    appointment = _locked(db, principal, appointment_id, data.version)
    previous = appointment.status
    if data.status not in TRANSITIONS[previous]:
        raise AppError(409, "invalid_status_change")
    zone = _zone(db, principal)
    now = datetime.now(zone)
    if data.status in {"arrived", "in_progress", "completed"} \
            and appointment.starts_at.astimezone(zone).date() > now.date():
        raise AppError(409, "too_early")
    if data.status == "no_show" and appointment.starts_at > now:
        raise AppError(409, "too_early")
    if data.status == "cancelled":
        if not data.reason:
            raise AppError(400, "reason_required")
        appointment.cancel_reason = data.reason
    appointment.status = data.status
    appointment.version += 1
    _flush(db)  # leaving no_show occupies the slot again and may conflict
    _log(db, principal, appointment, data.reason)
    audit.record(db, principal, "appointment.status_changed", "appointment", appointment.id,
                 before=previous, after=data.status)
    db.commit()
    return _one(db, principal, appointment.id)


def history(db: Session, principal: Principal, appointment_id: uuid.UUID) -> list[HistoryOut]:
    appointment = db.get(Appointment, appointment_id)
    if not appointment or not principal.covers("appointments.view", appointment.branch_id):
        raise not_found()
    zone = _zone(db, principal)
    rows = db.execute(select(AppointmentHistory, User.full_name)
                      .join(User, User.id == AppointmentHistory.user_id)
                      .where(AppointmentHistory.appointment_id == appointment.id)
                      .order_by(AppointmentHistory.created_at))
    return [HistoryOut(status=h.status, starts_at=_fmt(h.starts_at, zone), reason=h.reason,
                       user_name=name, created_at=_fmt(h.created_at, zone)) for h, name in rows]
