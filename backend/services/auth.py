from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from config import get_settings
from database import bind_tenant
from models import Clinic, LoginAttempt, User, UserSession
from services import audit
from services.access import Principal
from services.extras import check_second_factor
from utils.errors import AppError
from utils.security import hash_password, new_token, token_hash, verify_password


def _check_rate_limit(db: Session, email: str, ip: str) -> None:
    settings = get_settings()
    since = datetime.now(timezone.utc) - timedelta(minutes=settings.login_window_minutes)
    failed = select(func.count()).select_from(LoginAttempt).where(
        LoginAttempt.succeeded.is_(False), LoginAttempt.created_at > since, LoginAttempt.ip == ip)
    # Deliberately no block keyed on the address alone: strangers could lock anyone out.
    if db.scalar(failed.where(LoginAttempt.email == email)) >= settings.login_max_failures \
            or db.scalar(failed) >= settings.login_max_failures_per_ip:
        raise AppError(429, "too_many_attempts")


def login(db: Session, email: str, password: str, ip: str, code: str | None = None) -> str:
    email = email.strip().lower()
    # Serialise attempts from one address so parallel guesses cannot bypass the limit.
    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": f"login:{ip}"})
    _check_rate_limit(db, email, ip)
    found = db.execute(text("SELECT * FROM auth_lookup_user(:e)"), {"e": email}).first()
    matches = verify_password(found.password_hash if found else None, password)
    valid = bool(matches and found.active)
    db.add(LoginAttempt(email=email, ip=ip, succeeded=valid))
    if not valid:
        db.commit()
        raise AppError(401, "invalid_credentials")

    bind_tenant(db, found.clinic_id)
    if db.get(Clinic, found.clinic_id).is_demo and not get_settings().demo_allowed:
        raise AppError(401, "invalid_credentials")
    # Only reachable with the right password, so limiting per account cannot be abused by
    # strangers, and rotating addresses does not help guess the code.
    wrong_codes = db.scalar(select(func.count()).select_from(LoginAttempt).where(
        LoginAttempt.email == f"mfa:{email}", LoginAttempt.created_at >
        datetime.now(timezone.utc) - timedelta(minutes=get_settings().login_window_minutes)))
    if wrong_codes >= 10:
        raise AppError(429, "too_many_attempts")
    factor = check_second_factor(db, found.user_id, code)
    if factor != "ok":
        if factor == "wrong":
            db.add(LoginAttempt(email=f"mfa:{email}", ip=ip, succeeded=False))
            db.commit()
        raise AppError(401, "mfa_required" if factor == "required" else "wrong_code")
    token = new_token()
    now = datetime.now(timezone.utc)
    session = UserSession(clinic_id=found.clinic_id, user_id=found.user_id,
                          token_hash=token_hash(token), csrf_token=new_token(),
                          expires_at=now + timedelta(hours=get_settings().session_hours))
    db.add(session)
    user = db.get(User, found.user_id)
    db.flush()
    audit.record(db, Principal(user=user, session=session, ip=ip), "auth.login", "user", user.id)
    db.commit()
    return token


def revoke_sessions(db: Session, user_id, keep=None) -> None:
    statement = update(UserSession).where(UserSession.user_id == user_id,
                                          UserSession.revoked_at.is_(None))
    if keep:
        statement = statement.where(UserSession.id != keep)
    db.execute(statement.values(revoked_at=func.now()))


def logout(db: Session, principal: Principal) -> None:
    principal.session.revoked_at = func.now()
    audit.record(db, principal, "auth.logout", "user", principal.user_id)
    db.commit()


def change_password(db: Session, principal: Principal, current: str, new: str) -> None:
    if "@" not in principal.user.email:  # shared demo account, see services/demo.py
        raise AppError(403, "demo_account")
    if not verify_password(principal.user.password_hash, current):
        raise AppError(400, "wrong_current_password")
    if current == new:
        raise AppError(400, "password_unchanged")
    principal.user.password_hash = hash_password(new)
    principal.user.must_change_password = False
    revoke_sessions(db, principal.user_id, keep=principal.session.id)
    audit.record(db, principal, "auth.password_changed", "user", principal.user_id)
    db.commit()
