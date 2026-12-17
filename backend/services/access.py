import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from fastapi import Depends, Request
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from config import get_settings
from database import bind_tenant, get_db
from models import Clinic, RolePermission, User, UserRole, UserSession
from utils.errors import AppError, forbidden
from utils.net import client_ip
from utils.security import token_hash

SESSION_COOKIE = "medflow_session"
# In the shared demo these can be read but not changed.
DEMO_LOCKED = {"branches.manage", "users.manage", "roles.manage", "schedule.manage",
               "services.manage"}
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


@dataclass
class Principal:
    user: User
    session: UserSession
    ip: str | None
    # permission -> allowed branch ids, or None for every branch
    grants: dict[str, set[uuid.UUID] | None] = field(default_factory=dict)
    demo: bool = False

    @property
    def user_id(self) -> uuid.UUID:
        return self.user.id

    @property
    def clinic_id(self) -> uuid.UUID:
        return self.user.clinic_id

    def has(self, permission: str, branch_id: uuid.UUID | None = None) -> bool:
        if permission not in self.grants:
            return False
        branches = self.grants[permission]
        return branches is None or branch_id is None or branch_id in branches

    def covers(self, permission: str, branch_id: uuid.UUID | None) -> bool:
        """Like has(), but branch_id=None means 'all branches' and needs a clinic-wide grant."""
        if permission not in self.grants:
            return False
        branches = self.grants[permission]
        return branches is None or branch_id in branches


def load_grants(db: Session, user_id: uuid.UUID) -> dict[str, set[uuid.UUID] | None]:
    rows = db.execute(
        select(RolePermission.permission_code, UserRole.branch_id)
        .join(UserRole, UserRole.role_id == RolePermission.role_id)
        .where(UserRole.user_id == user_id)
    ).all()
    grants: dict[str, set[uuid.UUID] | None] = {}
    for code, branch_id in rows:
        if branch_id is None:
            grants[code] = None
        elif grants.get(code, set()) is not None:
            grants.setdefault(code, set()).add(branch_id)
    return grants


def authenticate(request: Request, db: Session = Depends(get_db)) -> Principal:
    """Resolve the session cookie, bind the tenant and enforce CSRF."""
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise AppError(401, "not_authenticated")
    found = db.execute(text("SELECT * FROM auth_lookup_session(:h)"), {"h": token_hash(token)}).first()
    if not found:
        raise AppError(401, "not_authenticated")
    bind_tenant(db, found.clinic_id)

    session = db.get(UserSession, found.session_id)
    user = db.get(User, session.user_id)
    now = datetime.now(timezone.utc)
    idle = timedelta(minutes=get_settings().session_idle_minutes)
    if session.revoked_at or session.expires_at <= now or session.last_seen_at + idle <= now \
            or not user.is_active:
        raise AppError(401, "session_expired")
    clinic = db.get(Clinic, user.clinic_id)
    if not clinic.is_active or (clinic.is_demo and not get_settings().demo_allowed):
        raise AppError(401, "session_expired")
    if request.method in UNSAFE_METHODS \
            and request.headers.get("X-CSRF-Token", "") != session.csrf_token:
        raise forbidden("csrf_failed")

    if now - session.last_seen_at > timedelta(minutes=1):
        session.last_seen_at = now
        db.commit()
    return Principal(user=user, session=session, grants=load_grants(db, user.id),
                     demo=clinic.is_demo,
                     ip=client_ip(request))


def current_user(principal: Principal = Depends(authenticate)) -> Principal:
    if principal.user.must_change_password:
        raise forbidden("password_change_required")
    return principal


def require(permission: str):
    def dependency(request: Request, principal: Principal = Depends(current_user)) -> Principal:
        if permission not in principal.grants:
            raise forbidden()
        if principal.demo and permission in DEMO_LOCKED and request.method in UNSAFE_METHODS:
            raise forbidden("demo_read_only")
        return principal
    return dependency
