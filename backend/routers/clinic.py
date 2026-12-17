import uuid
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from models import AuditLog, Branch
from schemas import (AssignmentsIn, PasswordResetIn, AuditOut, BranchIn, BranchOut, BranchUpdate, RoleOut, RolePermissionsIn,
                     UserCreate, UserOut, UserStatusIn)
from services import audit, dashboard, users
from services.access import Principal, require
from utils.errors import AppError, forbidden, not_found

router = APIRouter(tags=["clinic"])


@router.get("/dashboard")
def home(branch_id: uuid.UUID | None = None,
         principal: Principal = Depends(require("dashboard.view")), db: Session = Depends(get_db)):
    return dashboard.overview(db, principal, branch_id)


@router.get("/branches", response_model=list[BranchOut])
def branches(principal: Principal = Depends(require("branches.view")),
             db: Session = Depends(get_db)):
    statement = select(Branch).order_by(Branch.name)
    allowed = principal.grants["branches.view"]
    if allowed is not None:
        statement = statement.where(Branch.id.in_(allowed))
    return db.scalars(statement).all()


def _save_branch(db: Session, principal: Principal, branch: Branch, action: str) -> Branch:
    try:
        db.flush()
    except IntegrityError as error:
        db.rollback()
        raise AppError(409, "branch_name_taken") from error
    audit.record(db, principal, action, "branch", branch.id, name=branch.name,
                 is_active=branch.is_active)
    db.commit()
    return branch


@router.post("/branches", response_model=BranchOut, status_code=201)
def create_branch(data: BranchIn, principal: Principal = Depends(require("branches.manage")),
                  db: Session = Depends(get_db)):
    if principal.grants["branches.manage"] is not None:
        raise forbidden("branch_not_allowed")
    branch = Branch(id=uuid.uuid4(), clinic_id=principal.clinic_id, is_active=True,
                    **data.model_dump())
    db.add(branch)
    return _save_branch(db, principal, branch, "branch.created")


@router.put("/branches/{branch_id}", response_model=BranchOut)
def update_branch(branch_id: uuid.UUID, data: BranchUpdate,
                  principal: Principal = Depends(require("branches.manage")),
                  db: Session = Depends(get_db)):
    if not principal.covers("branches.manage", branch_id):
        raise forbidden("branch_not_allowed")
    branch = db.get(Branch, branch_id)
    if not branch:
        raise not_found()
    for field, value in data.model_dump().items():
        setattr(branch, field, value)
    return _save_branch(db, principal, branch, "branch.updated")


@router.get("/users", response_model=list[UserOut])
def list_users(principal: Principal = Depends(require("users.view")),
               db: Session = Depends(get_db)):
    return users.list_users(db, principal)


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(data: UserCreate, principal: Principal = Depends(require("users.manage")),
                db: Session = Depends(get_db)):
    return users.create(db, principal, data)


@router.put("/users/{user_id}/status", response_model=UserOut)
def user_status(user_id: uuid.UUID, data: UserStatusIn,
                principal: Principal = Depends(require("users.manage")),
                db: Session = Depends(get_db)):
    return users.set_active(db, principal, user_id, data.is_active)


@router.put("/users/{user_id}/roles", response_model=UserOut)
def user_roles(user_id: uuid.UUID, data: AssignmentsIn,
               principal: Principal = Depends(require("users.manage")),
               db: Session = Depends(get_db)):
    return users.set_assignments(db, principal, user_id, data.assignments, data.expected)


@router.post("/users/{user_id}/password", status_code=204)
def user_password(user_id: uuid.UUID, data: PasswordResetIn,
                  principal: Principal = Depends(require("users.manage")),
                  db: Session = Depends(get_db)):
    users.reset_password(db, principal, user_id, data.password)


@router.get("/roles", response_model=list[RoleOut])
def roles(principal: Principal = Depends(require("users.view")), db: Session = Depends(get_db)):
    return users.list_roles(db)


@router.put("/roles/{role_id}/permissions", response_model=RoleOut)
def role_permissions(role_id: uuid.UUID, data: RolePermissionsIn,
                     principal: Principal = Depends(require("roles.manage")),
                     db: Session = Depends(get_db)):
    return users.set_role_permissions(db, principal, role_id, data.permissions)


@router.get("/audit-logs", response_model=list[AuditOut])
def audit_logs(page: int = Query(1, ge=1, le=100_000), page_size: int = Query(50, ge=1, le=100),
               principal: Principal = Depends(require("audit.view")),
               db: Session = Depends(get_db)):
    if principal.grants["audit.view"] is not None:
        raise forbidden("branch_not_allowed")
    return db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id)
                      .limit(page_size).offset((page - 1) * page_size)).all()
