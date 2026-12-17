import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import Field
from sqlalchemy.orm import Session

from database import get_db
from schemas import AppointmentCreate, AppointmentOut, Strict, text
from schemas.operations import Money, Quantity, ReasonIn
from services import extras, scheduling
from services.access import Principal, current_user, require
from utils.errors import AppError

router = APIRouter()
DB = Depends(get_db)


def who(permission: str):
    return Depends(require(permission))


class BranchPriceIn(Strict):
    service_id: uuid.UUID
    branch_id: uuid.UUID
    price: Money
    valid_from: date


class WaitIn(Strict):
    branch_id: uuid.UUID
    patient_id: uuid.UUID
    from_date: date
    note: text(500) | None = None


class WaitStatusIn(Strict):
    status: Literal["booked", "removed"]


class SeriesIn(AppointmentCreate):
    every_weeks: Annotated[int, Field(ge=1, le=12)] = 1
    count: Annotated[int, Field(ge=2, le=24)]


class SupplierIn(Strict):
    name: text(200)
    phone: text(16) | None = None
    address: text(500) | None = None
    tax_id: text(20) | None = None


class OrderLineIn(Strict):
    item_id: uuid.UUID
    quantity: Quantity
    unit_cost: Money = Decimal(0)


class OrderIn(Strict):
    branch_id: uuid.UUID
    supplier_id: uuid.UUID
    items: Annotated[list[OrderLineIn], Field(min_length=1, max_length=100)]


class ReceiveIn(Strict):
    status: Literal["received", "cancelled"]
    batch: text(100) | None = None
    expires_on: date | None = None


class FollowUpIn(Strict):
    outcome: text(500, 2)
    next_date: date | None = None


class CodeIn(Strict):
    code: text(12, 6)


class PasswordIn(Strict):
    password: text(128)


# files
@router.get("/patients/{patient_id}/files")
def files(patient_id: uuid.UUID, p: Principal = who("medical.view"), db: Session = DB):
    return extras.list_files(db, p, patient_id)


async def raw_body(request: Request) -> bytes:
    """Stops reading as soon as the limit is passed."""
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > extras.MAX_FILE:
            raise AppError(413, "file_too_large")
        chunks.append(chunk)
    return b"".join(chunks)


@router.post("/patients/{patient_id}/files", status_code=201)
def upload(patient_id: uuid.UUID, name: str = Query(max_length=200),
           category: Literal["xray", "photo", "document"] = "document",
           p: Principal = who("medical.edit"), data: bytes = Depends(raw_body),
           db: Session = DB):
    return extras.add_file(db, p, patient_id, name, category, data)


@router.get("/files/{file_id}")
def download(file_id: uuid.UUID, p: Principal = who("medical.view"), db: Session = DB):
    found = extras.read_file(db, p, file_id)
    mode = "inline" if found["content_type"].startswith("image/") else "attachment"
    return Response(bytes(found["data"]), media_type=found["content_type"], headers={
        "Content-Disposition": f"{mode}; filename*=UTF-8''{quote(found['file_name'])}",
        "Content-Security-Policy": "default-src 'none'; sandbox"})


@router.post("/files/{file_id}/archive", status_code=204)
def archive(file_id: uuid.UUID, data: ReasonIn, p: Principal = who("medical.edit"),
            db: Session = DB):
    extras.archive_file(db, p, file_id, data.reason)


# prices
@router.get("/branch-prices")
def prices(p: Principal = who("services.view"), db: Session = DB):
    return extras.branch_price_list(db, p)


@router.post("/branch-prices", status_code=201)
def set_price(data: BranchPriceIn, p: Principal = who("services.manage"), db: Session = DB):
    return extras.set_branch_price(db, p, data)


# scheduling extras
@router.post("/appointments/series", response_model=list[AppointmentOut], status_code=201)
def series(data: SeriesIn, p: Principal = who("appointments.manage"), db: Session = DB):
    return scheduling.create_series(db, p, data)


@router.get("/waitlist")
def waiting(p: Principal = who("appointments.view"), db: Session = DB):
    return extras.waitlist(db, p)


@router.post("/waitlist", status_code=201)
def add_waiting(data: WaitIn, p: Principal = who("appointments.manage"), db: Session = DB):
    return extras.add_waiting(db, p, data)


@router.post("/waitlist/{entry_id}/status", status_code=204)
def close_waiting(entry_id: uuid.UUID, data: WaitStatusIn,
                  p: Principal = who("appointments.manage"), db: Session = DB):
    extras.close_waiting(db, p, entry_id, data.status)


# purchasing
@router.get("/suppliers")
def suppliers(p: Principal = who("inventory.view"), db: Session = DB):
    return extras.suppliers(db)


@router.post("/suppliers", status_code=201)
def add_supplier(data: SupplierIn, p: Principal = who("inventory.manage"), db: Session = DB):
    return extras.add_supplier(db, p, data)


@router.get("/purchase-orders")
def orders(branch_id: uuid.UUID, p: Principal = who("inventory.view"), db: Session = DB):
    return extras.purchase_orders(db, p, branch_id)


@router.post("/purchase-orders", status_code=201)
def add_order(data: OrderIn, p: Principal = who("inventory.manage"), db: Session = DB):
    return extras.add_order(db, p, data)


@router.post("/purchase-orders/{order_id}/status", status_code=204)
def settle(order_id: uuid.UUID, data: ReceiveIn, p: Principal = who("inventory.manage"),
           db: Session = DB):
    extras.settle_order(db, p, order_id, data.status, data.batch, data.expires_on)


@router.get("/expiring")
def expiring(branch_id: uuid.UUID, p: Principal = who("inventory.view"), db: Session = DB):
    return extras.expiring(db, p, branch_id)


# follow-ups
@router.post("/tasks/{task_id}/follow-up", status_code=204)
def follow_up(task_id: uuid.UUID, data: FollowUpIn, p: Principal = who("appointments.manage"),
              db: Session = DB):
    extras.follow_up(db, p, task_id, data)


# two-factor sign-in (own account only)
@router.post("/auth/mfa/setup")
def mfa_setup(p: Principal = Depends(current_user), db: Session = DB):
    return extras.mfa_setup(db, p)


@router.post("/auth/mfa/enable")
def mfa_enable(data: CodeIn, p: Principal = Depends(current_user), db: Session = DB):
    return {"recovery_codes": extras.mfa_enable(db, p, data.code)}


@router.post("/auth/mfa/disable", status_code=204)
def mfa_disable(data: PasswordIn, p: Principal = Depends(current_user), db: Session = DB):
    extras.mfa_disable(db, p, data.password)
