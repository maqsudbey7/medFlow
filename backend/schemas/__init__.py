import uuid
from datetime import date, datetime, time
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints,
                      field_validator, model_validator)

from utils.phone import normalize_phone
from utils.security import is_weak_password


def text(max_length: int, min_length: int = 1):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=min_length,
                                            max_length=max_length)]


Phone = Annotated[str, Field(max_length=32), AfterValidator(normalize_phone)]
def _strong(value: str) -> str:
    if is_weak_password(value):
        raise ValueError("weak_password")
    return value


Password = Annotated[str, Field(min_length=10, max_length=128), AfterValidator(_strong)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class LoginIn(Strict):
    email: text(254)
    password: Annotated[str, Field(min_length=1, max_length=128)]
    code: Annotated[str, Field(max_length=16)] | None = None


class PasswordChangeIn(Strict):
    current_password: Annotated[str, Field(min_length=1, max_length=128)]
    new_password: Password


class PatientFields(Strict):
    branch_id: uuid.UUID
    last_name: text(100)
    first_name: text(100)
    middle_name: text(100) | None = None
    birth_date: date | None = None
    gender: Annotated[str, Field(pattern="^(male|female)$")] | None = None
    phone: Phone
    address: text(500) | None = None
    phone2: Phone | None = None
    email: EmailStr | None = None
    notes: text(1000) | None = None
    emergency_contact_name: text(200) | None = None
    emergency_contact_phone: Phone | None = None

    @field_validator("birth_date")
    @classmethod
    def plausible_birth_date(cls, value: date | None) -> date | None:
        if value and not date(1900, 1, 1) <= value <= date.today():
            raise ValueError("invalid_birth_date")
        return value


class PatientCreate(PatientFields):
    confirm_duplicate: bool = False


class PatientUpdate(PatientFields):
    version: int


class PatientOut(Out):
    id: uuid.UUID
    branch_id: uuid.UUID
    card_number: int
    last_name: str
    first_name: str
    middle_name: str | None
    birth_date: date | None
    gender: str | None
    phone: str
    address: str | None
    phone2: str | None
    email: str | None
    notes: str | None
    emergency_contact_name: str | None
    emergency_contact_phone: str | None
    archived_at: datetime | None
    version: int
    created_at: datetime


class PatientRow(PatientOut):
    last_visit: date | None = None
    next_visit: str | None = None
    balance: Decimal | None = None  # only for users who may see money


class PatientPage(BaseModel):
    items: list[PatientRow]
    total: int
    page: int
    page_size: int


class ArchiveIn(Strict):
    archived: bool
    version: int


class AllergyIn(Strict):
    substance: text(200)
    reaction: text(500) | None = None


class RetractIn(Strict):
    reason: text(500, 3)


class AllergyOut(Out):
    id: uuid.UUID
    substance: str
    reaction: str | None
    created_at: datetime
    retracted_at: datetime | None
    retraction_reason: str | None


class BranchIn(Strict):
    name: text(200)
    address: text(500) | None = None
    phone: Phone | None = None


class BranchUpdate(BranchIn):
    is_active: bool = True


class BranchOut(Out):
    id: uuid.UUID
    name: str
    address: str | None
    phone: str | None
    is_active: bool


class Assignment(Strict):
    role_id: uuid.UUID
    branch_id: uuid.UUID | None = None


class UserCreate(Strict):
    email: EmailStr
    full_name: text(200)
    password: Password
    assignments: Annotated[list[Assignment], Field(min_length=1, max_length=50)]


class AssignmentsIn(Strict):
    expected: list[Assignment] | None = None  # what the editor saw
    assignments: Annotated[list[Assignment], Field(min_length=1, max_length=50)]


class PasswordResetIn(Strict):
    password: Password


class UserStatusIn(Strict):
    is_active: bool


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    is_active: bool
    assignments: list[Assignment]


class RoleOut(BaseModel):
    id: uuid.UUID
    code: str
    name_uz: str
    name_ru: str
    permissions: list[str]


class RolePermissionsIn(Strict):
    permissions: list[str]


class AuditOut(Out):
    id: uuid.UUID
    user_id: uuid.UUID | None
    action: str
    entity_type: str
    entity_id: uuid.UUID | None
    details: dict
    ip: str | None
    created_at: datetime


def _five_minute_step(value: datetime) -> datetime:
    if value.tzinfo is not None or value.second or value.microsecond or value.minute % 5:
        raise ValueError("use clinic local time in 5 minute steps")
    if not 2000 <= value.year <= 2100:
        raise ValueError("year out of range")
    return value


# Wall-clock time of the clinic, without offset. The server applies the clinic timezone.
LocalTime = Annotated[datetime, AfterValidator(_five_minute_step)]
Duration = Annotated[int, Field(ge=5, le=480, multiple_of=5)]


class DoctorIn(Strict):
    user_id: uuid.UUID
    specialty: text(100) | None = None
    default_duration_min: Duration = 30
    buffer_min: Annotated[int, Field(ge=0, le=120, multiple_of=5)] = 0
    commission_percent: Annotated[float, Field(ge=0, le=100)] = 0
    salary: Annotated[float, Field(ge=0, le=10**12)] = 0
    per_procedure: Annotated[float, Field(ge=0, le=10**12)] = 0
    is_active: bool = True


class DoctorOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    full_name: str
    specialty: str | None
    default_duration_min: int
    buffer_min: int
    commission_percent: float
    salary: float
    per_procedure: float
    is_active: bool
    branch_ids: list[uuid.UUID]


class RoomIn(Strict):
    branch_id: uuid.UUID
    name: text(100)
    is_active: bool = True


class RoomOut(Out):
    id: uuid.UUID
    branch_id: uuid.UUID
    name: str
    is_active: bool


class Interval(Strict):
    weekday: Annotated[int, Field(ge=0, le=6)]
    start_time: time
    end_time: time

    @model_validator(mode="after")
    def ordered(self):
        if self.end_time <= self.start_time or self.start_time.tzinfo or self.end_time.tzinfo:
            raise ValueError("invalid_interval")
        return self


class ScheduleIn(Strict):
    branch_id: uuid.UUID
    intervals: Annotated[list[Interval], Field(max_length=40)]


class TimeOffIn(Strict):
    starts_at: LocalTime
    ends_at: LocalTime
    reason: text(200) | None = None


class TimeOffOut(BaseModel):
    id: uuid.UUID
    starts_at: str
    ends_at: str
    reason: str | None
    affected_appointments: int = 0


class SlotIn(Strict):
    doctor_id: uuid.UUID
    room_id: uuid.UUID | None = None
    starts_at: LocalTime
    duration_min: Duration
    override_hours: bool = False


class AppointmentCreate(SlotIn):
    branch_id: uuid.UUID
    patient_id: uuid.UUID
    note: text(500) | None = None


class RescheduleIn(SlotIn):
    version: int


Status = Annotated[str, Field(pattern="^(confirmed|arrived|in_progress|completed|cancelled|no_show)$")]


class StatusIn(Strict):
    status: Status
    version: int
    reason: text(500, 3) | None = None


class AppointmentOut(BaseModel):
    id: uuid.UUID
    branch_id: uuid.UUID
    patient_id: uuid.UUID
    patient_name: str
    patient_card: int
    patient_phone: str
    doctor_id: uuid.UUID
    doctor_name: str
    room_id: uuid.UUID | None
    date: date
    start: str
    end: str
    status: str
    note: str | None
    cancel_reason: str | None
    version: int
    next_statuses: list[str]
    can_reschedule: bool


class HistoryOut(BaseModel):
    status: str
    starts_at: str
    reason: str | None
    user_name: str
    created_at: str


class MedicalEntryIn(Strict):
    kind: Literal["condition", "medication", "history", "note"]
    title: text(200)
    details: text(2000) | None = None


class ConsentIn(Strict):
    kind: Literal["treatment", "data", "marketing"]
    method: Literal["written", "verbal"]
    note: text(500) | None = None
