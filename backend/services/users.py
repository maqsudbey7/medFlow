"""Staff and role management. Nobody can grant access they do not hold themselves."""
import uuid

from sqlalchemy import delete, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import Branch, Role, RolePermission, User, UserRole
from permissions import PERMISSIONS
from schemas import RoleOut, UserCreate, UserOut
from services import audit
from services.access import Principal, load_grants
from services.auth import revoke_sessions
from utils.errors import AppError, forbidden, not_found
from utils.security import hash_password


def list_roles(db: Session) -> list[RoleOut]:
    links = db.execute(select(RolePermission.role_id, RolePermission.permission_code)).all()
    by_role: dict[uuid.UUID, list[str]] = {}
    for role_id, code in links:
        by_role.setdefault(role_id, []).append(code)
    return [RoleOut(id=r.id, code=r.code, name_uz=r.name_uz, name_ru=r.name_ru,
                    permissions=sorted(by_role.get(r.id, [])))
            for r in db.scalars(select(Role).order_by(Role.name_uz))]


def _to_out(user: User, links: list[UserRole]) -> UserOut:
    return UserOut(id=user.id, email=user.email, full_name=user.full_name,
                   is_active=user.is_active,
                   assignments=[{"role_id": x.role_id, "branch_id": x.branch_id}
                                for x in links if x.user_id == user.id])


def list_users(db: Session, principal: Principal) -> list[UserOut]:
    links = db.scalars(select(UserRole)).all()
    users = db.scalars(select(User).order_by(User.full_name)).all()
    allowed = principal.grants["users.view"]
    if allowed is not None:
        visible = {x.user_id for x in links if x.branch_id in allowed}
        users = [u for u in users if u.id in visible]
        links = [x for x in links if x.branch_id in allowed]
    return [_to_out(u, links) for u in users]


def _links(db: Session, principal: Principal, user_id: uuid.UUID, assignments) -> list[UserRole]:
    links = []
    roles = {r.id: r for r in list_roles(db)}
    for role_id, branch_id in {(a.role_id, a.branch_id) for a in assignments}:
        role = roles.get(role_id)
        if not role:
            raise AppError(400, "invalid_role")
        if branch_id is not None and not db.get(Branch, branch_id):
            raise AppError(400, "invalid_branch")
        if not principal.covers("users.manage", branch_id):
            raise forbidden("branch_not_allowed")
        if not all(principal.covers(p, branch_id) for p in role.permissions):
            raise forbidden("cannot_grant_more_than_own")
        links.append(UserRole(clinic_id=principal.clinic_id, user_id=user_id,
                              role_id=role_id, branch_id=branch_id))
    return links


def create(db: Session, principal: Principal, data: UserCreate) -> UserOut:
    user = User(id=uuid.uuid4(), clinic_id=principal.clinic_id, email=data.email.lower(),
                full_name=data.full_name, password_hash=hash_password(data.password))
    links = _links(db, principal, user.id, data.assignments)
    db.add(user)
    try:
        db.flush()
    except IntegrityError as error:
        db.rollback()
        raise AppError(409, "email_taken") from error
    db.add_all(links)
    audit.record(db, principal, "user.created", "user", user.id,
                 assignments=[[str(x.role_id), str(x.branch_id)] for x in links])
    db.commit()
    return _to_out(user, links)


def _manageable(db: Session, principal: Principal, user_id: uuid.UUID):
    """Another account that holds nothing the actor lacks."""
    if user_id == principal.user_id:
        raise AppError(400, "cannot_change_own_status")
    user = db.get(User, user_id, with_for_update=True)
    if not user:
        raise not_found()
    if "@" not in user.email:  # shared demo account, see services/demo.py
        raise forbidden("demo_account")
    links = db.scalars(select(UserRole).where(UserRole.user_id == user.id)).all()
    if not all(principal.covers("users.manage", x.branch_id) for x in links):
        raise forbidden("branch_not_allowed")
    for code, branches in load_grants(db, user.id).items():
        if not all(principal.covers(code, b) for b in (branches or [None])):
            raise forbidden("cannot_manage_higher_role")
    return user, links


def set_assignments(db: Session, principal: Principal, user_id: uuid.UUID, assignments,
                    expected=None) -> UserOut:
    user, old = _manageable(db, principal, user_id)
    if expected is not None and {(a.role_id, a.branch_id) for a in expected} \
            != {(x.role_id, x.branch_id) for x in old}:
        raise AppError(409, "version_conflict")
    links = _links(db, principal, user.id, assignments)
    before = [[str(x.role_id), str(x.branch_id)] for x in old]
    db.execute(delete(UserRole).where(UserRole.user_id == user.id))
    db.add_all(links)
    audit.record(db, principal, "user.roles_changed", "user", user.id, before=before,
                 after=[[str(x.role_id), str(x.branch_id)] for x in links])
    db.commit()
    return _to_out(user, links)


def reset_password(db: Session, principal: Principal, user_id: uuid.UUID, password: str) -> None:
    """For a forgotten password: a new temporary one, which must be changed at next login."""
    user, _ = _manageable(db, principal, user_id)
    user.password_hash = hash_password(password)
    user.must_change_password = True
    db.execute(text("UPDATE users SET totp_enabled = false, totp_secret = NULL, "
                    "recovery_hashes = '{}' WHERE id = :i"), {"i": user.id})
    revoke_sessions(db, user.id)
    audit.record(db, principal, "user.password_reset", "user", user.id)
    db.commit()


def set_active(db: Session, principal: Principal, user_id: uuid.UUID, active: bool) -> UserOut:
    user, links = _manageable(db, principal, user_id)
    user.is_active = active
    if not active:
        revoke_sessions(db, user.id)
    audit.record(db, principal, "user.activated" if active else "user.deactivated",
                 "user", user.id)
    db.commit()
    return _to_out(user, links)


def set_role_permissions(db: Session, principal: Principal, role_id: uuid.UUID,
                         permissions: list[str]) -> RoleOut:
    role = db.get(Role, role_id)
    if not role:
        raise not_found()
    if role.code == "owner":
        raise AppError(400, "owner_role_locked")
    wanted = set(permissions)
    if not wanted <= set(PERMISSIONS):
        raise AppError(400, "unknown_permission")
    if principal.grants["roles.manage"] is not None \
            or not all(principal.covers(p, None) for p in wanted):
        raise forbidden("cannot_grant_more_than_own")
    before = sorted(db.scalars(select(RolePermission.permission_code)
                               .where(RolePermission.role_id == role.id)))
    db.execute(delete(RolePermission).where(RolePermission.role_id == role.id))
    db.add_all(RolePermission(clinic_id=principal.clinic_id, role_id=role.id, permission_code=p)
               for p in wanted)
    audit.record(db, principal, "role.permissions_changed", "role", role.id,
                 before=before, after=sorted(wanted))
    db.commit()
    return next(r for r in list_roles(db) if r.id == role_id)
