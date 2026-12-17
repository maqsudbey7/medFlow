from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from config import get_settings
from database import get_db
from models import Clinic
from schemas import LoginIn, PasswordChangeIn
from services import auth
from services.demo import ACCOUNTS
from utils.net import client_ip
from services.access import SESSION_COOKIE, Principal, authenticate

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", status_code=204)
def login(data: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    ip = client_ip(request)
    token = auth.login(db, data.email, data.password, ip, data.code)
    settings = get_settings()
    response.set_cookie(SESSION_COOKIE, token, max_age=settings.session_hours * 3600,
                        httponly=True, secure=settings.cookie_secure, samesite="lax", path="/api")


@router.get("/demo")
def demo_accounts():
    """Public on purpose: the login page offers these when the demo is switched on."""
    if not get_settings().demo_allowed:
        return {"accounts": []}
    return {"accounts": [{"login": login, "name": name} for login, _, name in ACCOUNTS]}


@router.get("/me")
def me(principal: Principal = Depends(authenticate), db: Session = Depends(get_db)):
    clinic = db.get(Clinic, principal.clinic_id)
    return {
        "user": {"id": principal.user.id, "email": principal.user.email,
                 "full_name": principal.user.full_name,
                 "must_change_password": principal.user.must_change_password,
                 "mfa_enabled": principal.user.totp_enabled},
        "clinic": {"id": clinic.id, "name": clinic.name, "timezone": clinic.timezone,
                   "currency": clinic.currency},
        "permissions": {code: None if branches is None else sorted(map(str, branches))
                        for code, branches in principal.grants.items()},
        "csrf_token": principal.session.csrf_token,
    }


@router.post("/logout", status_code=204)
def logout(response: Response, principal: Principal = Depends(authenticate),
           db: Session = Depends(get_db)):
    auth.logout(db, principal)
    response.delete_cookie(SESSION_COOKIE, path="/api")


@router.post("/change-password", status_code=204)
def change_password(data: PasswordChangeIn, principal: Principal = Depends(authenticate),
                    db: Session = Depends(get_db)):
    auth.change_password(db, principal, data.current_password, data.new_password)
