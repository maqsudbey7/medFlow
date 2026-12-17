"""Public demo clinic with one account per role, where the password equals the login.

Anyone who knows the address can sign in, so it must never hold real data. It is a separate
tenant, created only when MEDFLOW_DEMO=true. Logins without "@" exist only here (the API
requires real email addresses), and such accounts cannot be changed from the application.
Every start restores their passwords, roles and role permissions.
"""
import uuid
from datetime import datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from models import (Appointment, Branch, Clinic, Doctor, DoctorSchedule, Patient, Role,
                    RolePermission, Room, User, UserRole)
from permissions import ROLE_TEMPLATES
from services.provisioning import create_clinic
from utils.security import hash_password

ACCOUNTS = [  # login (= password), role, display name
    ("admin", "admin", "Administrator"),
    ("egasi", "owner", "Klinika egasi"),
    ("registrator", "receptionist", "Nilufar Registrator"),
    ("stomatolog", "dentist", "Dr. Sardor Aliyev"),
    ("yordamchi", "assistant", "Yordamchi"),
    ("kassir", "cashier", "Kassir"),
    ("buxgalter", "accountant", "Buxgalter"),
    ("ombor", "inventory_manager", "Ombor mudiri"),
    ("laborant", "lab_employee", "Laborant"),
]

SERVICES = [("Konsultatsiya", "Ko‘rik", 100_000), ("Plomba qo‘yish", "Terapiya", 350_000),
            ("Tish tozalash", "Gigiyena", 250_000), ("Kanal davolash", "Terapiya", 600_000),
            ("Tish olish", "Xirurgiya", 300_000), ("Metall-keramika koronka", "Ortopediya", 900_000)]

PATIENTS = [("Karimov", "Aziz", "+998901234501"), ("Rahimova", "Dilnoza", "+998901234502"),
            ("Toshpulatov", "Jasur", "+998901234503"), ("Yusupova", "Madina", "+998901234504"),
            ("Ergashev", "Bekzod", "+998901234505")]


def is_demo_login(login: str) -> bool:
    return "@" not in login


def ensure_demo(db: Session) -> None:
    """Run with the owner connection. Safe to call on every start."""
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext('medflow-demo'))"))
    owner = db.scalar(select(User).where(User.email == "egasi"))
    if not owner:
        clinic, _, owner = create_clinic(
            db, clinic_name="Demo Stomatologiya", branch_name="Markaziy filial",
            owner_email="egasi", owner_name="Klinika egasi", owner_password="egasi",
            must_change_password=False)
        _sample_data(db, clinic, owner)
    clinic_id = owner.clinic_id
    db.execute(text("UPDATE clinics SET is_demo = true, is_active = true WHERE id = :c"),
               {"c": clinic_id})
    # Undo what a visitor may have left: extra accounts and a switched-off main branch.
    db.execute(text("UPDATE users SET is_active = false WHERE clinic_id = :c AND email LIKE '%@%'"),
               {"c": clinic_id})
    db.execute(text("UPDATE branches SET is_active = true WHERE clinic_id = :c AND id = "
                    "(SELECT id FROM branches WHERE clinic_id = :c ORDER BY created_at LIMIT 1)"),
               {"c": clinic_id})
    roles = {r.code: r for r in db.scalars(select(Role).where(Role.clinic_id == clinic_id))}
    for code, (_, _, permissions) in ROLE_TEMPLATES.items():
        db.execute(delete(RolePermission).where(RolePermission.role_id == roles[code].id))
        db.add_all(RolePermission(clinic_id=clinic_id, role_id=roles[code].id, permission_code=p)
                   for p in permissions)
    for login, role, name in ACCOUNTS:
        user = db.scalar(select(User).where(User.email == login))
        if not user:
            user = User(id=uuid.uuid4(), clinic_id=clinic_id, email=login, full_name=name,
                        password_hash="")
            db.add(user)
        user.password_hash = hash_password(login)
        user.full_name, user.is_active, user.must_change_password = name, True, False
        db.flush()
        db.execute(delete(UserRole).where(UserRole.user_id == user.id))
        db.add(UserRole(clinic_id=clinic_id, user_id=user.id, role_id=roles[role].id,
                        branch_id=None))
        db.execute(text("DELETE FROM login_attempts WHERE email = :e"), {"e": login})
    db.flush()
    _sample_doctor(db, clinic_id)


def disable_demo(db: Session) -> None:
    """Called at start-up whenever the demo is not allowed: closes it, keeps the data."""
    db.execute(text("UPDATE sessions SET revoked_at = now() WHERE revoked_at IS NULL AND "
                    "clinic_id IN (SELECT id FROM clinics WHERE is_demo)"))
    db.execute(text("UPDATE clinics SET is_active = false WHERE is_demo"))


def _sample_data(db: Session, clinic: Clinic, owner: User) -> None:
    branch = db.scalar(select(Branch).where(Branch.clinic_id == clinic.id))
    for name, category, price in SERVICES:
        db.execute(text("INSERT INTO services (id, clinic_id, name, category, price) "
                        "VALUES (:i, :c, :n, :g, :p)"),
                   {"i": uuid.uuid4(), "c": clinic.id, "n": name, "g": category,
                    "p": Decimal(price)})
    for number, (last, first, phone) in enumerate(PATIENTS, start=1):
        db.add(Patient(id=uuid.uuid4(), clinic_id=clinic.id, branch_id=branch.id,
                       card_number=number, last_name=last, first_name=first, phone=phone,
                       created_by=owner.id))
    clinic.next_card_number = len(PATIENTS) + 1
    db.add(Room(id=uuid.uuid4(), clinic_id=clinic.id, branch_id=branch.id, name="1-xona"))
    for name, unit, minimum, quantity in [("Qo‘lqop", "juft", 100, 240),
                                          ("Anestetik karpula", "dona", 50, 30)]:
        item = uuid.uuid4()
        db.execute(text("INSERT INTO inventory_items (id, clinic_id, name, unit, min_quantity) "
                        "VALUES (:i, :c, :n, :u, :m)"),
                   {"i": item, "c": clinic.id, "n": name, "u": unit, "m": minimum})
        db.execute(text("INSERT INTO stock_movements (id, clinic_id, branch_id, item_id, kind, "
                        "quantity, created_by) VALUES (:i, :c, :b, :t, 'purchase', :q, :u)"),
                   {"i": uuid.uuid4(), "c": clinic.id, "b": branch.id, "t": item,
                    "q": quantity, "u": owner.id})
    db.flush()


def _sample_doctor(db: Session, clinic_id: uuid.UUID) -> None:
    """The dentist account is a bookable doctor with a few upcoming visits."""
    user = db.scalar(select(User).where(User.email == "stomatolog"))
    if db.scalar(select(Doctor).where(Doctor.user_id == user.id)):
        return
    branch = db.scalar(select(Branch).where(Branch.clinic_id == clinic_id))
    doctor = Doctor(id=uuid.uuid4(), clinic_id=clinic_id, user_id=user.id,
                    specialty="Terapevt-stomatolog")
    db.add(doctor)
    db.flush()
    db.add_all(DoctorSchedule(clinic_id=clinic_id, doctor_id=doctor.id, branch_id=branch.id,
                              weekday=day, start_time=time(9), end_time=time(18))
               for day in range(7))
    zone = ZoneInfo(db.get(Clinic, clinic_id).timezone)
    today = datetime.now(zone).date()
    patients = db.scalars(select(Patient).where(Patient.clinic_id == clinic_id)
                          .order_by(Patient.card_number)).all()
    for index, patient in enumerate(patients):
        start = datetime.combine(today + timedelta(days=index // 3),
                                 time(10 + 2 * (index % 3)), zone)
        db.add(Appointment(id=uuid.uuid4(), clinic_id=clinic_id, branch_id=branch.id,
                           patient_id=patient.id, doctor_id=doctor.id, starts_at=start,
                           ends_at=start + timedelta(minutes=30),
                           blocked_until=start + timedelta(minutes=30), created_by=user.id))
    db.flush()
