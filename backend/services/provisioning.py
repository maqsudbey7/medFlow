"""Clinic creation. Runs with the owner connection (CLI today, super-admin module later)."""
import uuid

from sqlalchemy.orm import Session

from models import Branch, Clinic, Role, RolePermission, User, UserRole
from permissions import ROLE_TEMPLATES
from utils.security import hash_password


def create_clinic(db: Session, *, clinic_name: str, branch_name: str, owner_email: str,
                  owner_name: str, owner_password: str, must_change_password: bool = True):
    clinic = Clinic(id=uuid.uuid4(), name=clinic_name)
    db.add(clinic)
    db.flush()
    branch = Branch(id=uuid.uuid4(), clinic_id=clinic.id, name=branch_name)
    owner = User(id=uuid.uuid4(), clinic_id=clinic.id, email=owner_email.strip().lower(),
                 full_name=owner_name, password_hash=hash_password(owner_password),
                 must_change_password=must_change_password)
    db.add_all([branch, owner])
    db.flush()
    roles = {}
    for code, (name_uz, name_ru, permissions) in ROLE_TEMPLATES.items():
        role = Role(id=uuid.uuid4(), clinic_id=clinic.id, code=code,
                    name_uz=name_uz, name_ru=name_ru)
        db.add(role)
        db.flush()
        db.add_all(RolePermission(clinic_id=clinic.id, role_id=role.id, permission_code=p)
                   for p in permissions)
        roles[code] = role
    db.add(UserRole(clinic_id=clinic.id, user_id=owner.id, role_id=roles["owner"].id,
                    branch_id=None))
    db.flush()
    return clinic, branch, owner
