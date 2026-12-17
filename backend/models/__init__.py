"""ORM mappings. The schema itself (constraints, RLS, grants) is owned by migrations/."""
import uuid
from datetime import date, datetime, time

from sqlalchemy import DateTime, FetchedValue, ForeignKey, Numeric, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    type_annotation_map = {datetime: DateTime(timezone=True), dict: JSONB}


def _pk() -> Mapped[uuid.UUID]:
    return mapped_column(primary_key=True, default=uuid.uuid4)


def _now() -> Mapped[datetime]:
    return mapped_column(server_default=text("now()"))


class Clinic(Base):
    __tablename__ = "clinics"
    id: Mapped[uuid.UUID] = _pk()
    name: Mapped[str]
    timezone: Mapped[str] = mapped_column(server_default=FetchedValue())
    currency: Mapped[str] = mapped_column(String(3), server_default=FetchedValue())
    is_active: Mapped[bool] = mapped_column(server_default=FetchedValue())
    is_demo: Mapped[bool] = mapped_column(server_default=FetchedValue())
    next_card_number: Mapped[int] = mapped_column(server_default=FetchedValue())
    created_at: Mapped[datetime] = _now()


class Branch(Base):
    __tablename__ = "branches"
    id: Mapped[uuid.UUID] = _pk()
    clinic_id: Mapped[uuid.UUID]
    name: Mapped[str]
    address: Mapped[str | None]
    phone: Mapped[str | None]
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = _now()


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = _pk()
    clinic_id: Mapped[uuid.UUID]
    email: Mapped[str]
    full_name: Mapped[str]
    password_hash: Mapped[str]
    totp_enabled: Mapped[bool] = mapped_column(server_default=FetchedValue())
    must_change_password: Mapped[bool] = mapped_column(default=True)
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = _now()


class Role(Base):
    __tablename__ = "roles"
    id: Mapped[uuid.UUID] = _pk()
    clinic_id: Mapped[uuid.UUID]
    code: Mapped[str]
    name_uz: Mapped[str]
    name_ru: Mapped[str]


class RolePermission(Base):
    __tablename__ = "role_permissions"
    role_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    permission_code: Mapped[str] = mapped_column(primary_key=True)
    clinic_id: Mapped[uuid.UUID]


class UserRole(Base):
    __tablename__ = "user_roles"
    id: Mapped[uuid.UUID] = _pk()
    clinic_id: Mapped[uuid.UUID]
    user_id: Mapped[uuid.UUID]
    role_id: Mapped[uuid.UUID]
    branch_id: Mapped[uuid.UUID | None]  # NULL = every branch of the clinic


class UserSession(Base):
    __tablename__ = "sessions"
    id: Mapped[uuid.UUID] = _pk()
    clinic_id: Mapped[uuid.UUID]
    user_id: Mapped[uuid.UUID]
    token_hash: Mapped[str]
    csrf_token: Mapped[str]
    created_at: Mapped[datetime] = _now()
    last_seen_at: Mapped[datetime] = _now()
    expires_at: Mapped[datetime]
    revoked_at: Mapped[datetime | None]


class LoginAttempt(Base):
    __tablename__ = "login_attempts"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str]
    ip: Mapped[str]
    succeeded: Mapped[bool]
    created_at: Mapped[datetime] = _now()


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[uuid.UUID] = _pk()
    clinic_id: Mapped[uuid.UUID]
    user_id: Mapped[uuid.UUID | None]
    action: Mapped[str]
    entity_type: Mapped[str]
    entity_id: Mapped[uuid.UUID | None]
    details: Mapped[dict]
    ip: Mapped[str | None]
    created_at: Mapped[datetime] = _now()


class Patient(Base):
    __tablename__ = "patients"
    id: Mapped[uuid.UUID] = _pk()
    clinic_id: Mapped[uuid.UUID]
    branch_id: Mapped[uuid.UUID]
    card_number: Mapped[int]
    last_name: Mapped[str]
    first_name: Mapped[str]
    middle_name: Mapped[str | None]
    birth_date: Mapped[date | None]
    gender: Mapped[str | None]
    phone: Mapped[str]
    address: Mapped[str | None]
    phone2: Mapped[str | None]
    email: Mapped[str | None]
    notes: Mapped[str | None]
    emergency_contact_name: Mapped[str | None]
    emergency_contact_phone: Mapped[str | None]
    archived_at: Mapped[datetime | None]
    version: Mapped[int] = mapped_column(default=1)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = _now()
    updated_at: Mapped[datetime] = _now()


class PatientAllergy(Base):
    __tablename__ = "patient_allergies"
    id: Mapped[uuid.UUID] = _pk()
    clinic_id: Mapped[uuid.UUID]
    patient_id: Mapped[uuid.UUID]
    substance: Mapped[str]
    reaction: Mapped[str | None]
    created_by: Mapped[uuid.UUID]
    created_at: Mapped[datetime] = _now()
    retracted_at: Mapped[datetime | None]
    retracted_by: Mapped[uuid.UUID | None]
    retraction_reason: Mapped[str | None]


class Doctor(Base):
    __tablename__ = "doctors"
    id: Mapped[uuid.UUID] = _pk()
    clinic_id: Mapped[uuid.UUID]
    user_id: Mapped[uuid.UUID]
    specialty: Mapped[str | None]
    default_duration_min: Mapped[int] = mapped_column(default=30)
    buffer_min: Mapped[int] = mapped_column(default=0)
    commission_percent: Mapped[float] = mapped_column(Numeric(5, 2), default=0)
    salary: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    per_procedure: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    is_active: Mapped[bool] = mapped_column(default=True)


class Room(Base):
    __tablename__ = "rooms"
    id: Mapped[uuid.UUID] = _pk()
    clinic_id: Mapped[uuid.UUID]
    branch_id: Mapped[uuid.UUID]
    name: Mapped[str]
    is_active: Mapped[bool] = mapped_column(default=True)


class DoctorSchedule(Base):
    __tablename__ = "doctor_schedules"
    id: Mapped[uuid.UUID] = _pk()
    clinic_id: Mapped[uuid.UUID]
    doctor_id: Mapped[uuid.UUID]
    branch_id: Mapped[uuid.UUID]
    weekday: Mapped[int]  # 0 = Monday
    start_time: Mapped[time]
    end_time: Mapped[time]


class DoctorTimeOff(Base):
    __tablename__ = "doctor_time_off"
    id: Mapped[uuid.UUID] = _pk()
    clinic_id: Mapped[uuid.UUID]
    doctor_id: Mapped[uuid.UUID]
    starts_at: Mapped[datetime]
    ends_at: Mapped[datetime]
    reason: Mapped[str | None]
    cancelled_at: Mapped[datetime | None]


class Appointment(Base):
    __tablename__ = "appointments"
    id: Mapped[uuid.UUID] = _pk()
    clinic_id: Mapped[uuid.UUID]
    branch_id: Mapped[uuid.UUID]
    patient_id: Mapped[uuid.UUID]
    doctor_id: Mapped[uuid.UUID]
    room_id: Mapped[uuid.UUID | None]
    starts_at: Mapped[datetime]
    ends_at: Mapped[datetime]
    blocked_until: Mapped[datetime]
    series_id: Mapped[uuid.UUID | None]
    status: Mapped[str] = mapped_column(default="scheduled")
    note: Mapped[str | None]
    cancel_reason: Mapped[str | None]
    version: Mapped[int] = mapped_column(default=1)
    created_by: Mapped[uuid.UUID]
    created_at: Mapped[datetime] = _now()


class AppointmentHistory(Base):
    __tablename__ = "appointment_history"
    id: Mapped[uuid.UUID] = _pk()
    clinic_id: Mapped[uuid.UUID]
    appointment_id: Mapped[uuid.UUID]
    status: Mapped[str]
    starts_at: Mapped[datetime]
    reason: Mapped[str | None]
    user_id: Mapped[uuid.UUID]
    created_at: Mapped[datetime] = mapped_column(server_default=text("clock_timestamp()"))
