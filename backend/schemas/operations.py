import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import Field, model_validator

from schemas import Strict, text

Money = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)]
Positive = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]
Quantity = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=3)]
Method = Literal["cash", "card", "transfer"]
Tooth = Annotated[int, Field(ge=11, le=85)]


class ServiceIn(Strict):
    name: text(200)
    category: text(100) | None = None
    price: Money
    is_active: bool = True


class ConditionIn(Strict):
    name: text(100)
    color: Annotated[str, Field(pattern="^#[0-9a-f]{6}$")]


class ToothIn(Strict):
    tooth: Tooth
    surfaces: Annotated[str, Field(pattern="^M?O?D?V?L?$")] = ""
    condition_id: uuid.UUID
    note: text(500) | None = None
    appointment_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def fdi(self):
        quadrant, position = divmod(self.tooth, 10)
        if not 1 <= position <= (8 if quadrant <= 4 else 5):
            raise ValueError("invalid_tooth")
        return self


class ReasonIn(Strict):
    reason: text(500, 3)


class LineIn(Strict):
    service_id: uuid.UUID
    quantity: Annotated[int, Field(ge=1, le=100)] = 1
    discount: Money = Decimal(0)
    tooth: Tooth | None = None
    surfaces: Annotated[str, Field(pattern="^M?O?D?V?L?$")] = ""
    doctor_id: uuid.UUID | None = None
    duration_min: Annotated[int, Field(ge=5, le=480)] | None = None


class PlanIn(Strict):
    title: text(200)
    items: Annotated[list[LineIn], Field(min_length=1, max_length=100)]


class PlanDecisionIn(Strict):
    status: Literal["approved", "cancelled"]
    note: text(500, 3)


class ProgressIn(Strict):
    status: Literal["in_progress", "completed", "cancelled"]


class InvoiceIn(Strict):
    patient_id: uuid.UUID
    branch_id: uuid.UUID
    treatment_item_ids: Annotated[list[uuid.UUID], Field(max_length=100)] = []
    lines: Annotated[list[LineIn], Field(max_length=100)] = []

    @model_validator(mode="after")
    def not_empty(self):
        if not self.treatment_item_ids and not self.lines:
            raise ValueError("empty_invoice")
        return self


class PaymentIn(Strict):
    patient_id: uuid.UUID
    branch_id: uuid.UUID
    amount: Positive
    method: Method
    invoice_id: uuid.UUID | None = None  # none = advance payment
    idempotency_key: uuid.UUID


class AllocateIn(Strict):
    invoice_id: uuid.UUID


class RefundIn(Strict):
    payment_id: uuid.UUID
    invoice_id: uuid.UUID | None = None
    amount: Positive
    reason: text(500, 3)


class ShiftOpenIn(Strict):
    branch_id: uuid.UUID
    opening_amount: Money


class ShiftCloseIn(Strict):
    counted_amount: Money
    difference_reason: text(500) | None = None


class ExpenseIn(Strict):
    branch_id: uuid.UUID
    category: text(100)
    description: text(500) | None = None
    amount: Positive
    method: Method


class ItemIn(Strict):
    name: text(200)
    unit: text(20)
    min_quantity: Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=3)] = Decimal(0)
    is_active: bool = True


class MovementIn(Strict):
    branch_id: uuid.UUID
    item_id: uuid.UUID
    kind: Literal["purchase", "consume", "return", "writeoff", "adjust"]
    quantity: Annotated[Decimal, Field(max_digits=12, decimal_places=3)]
    unit_cost: Money | None = None
    supplier: text(200) | None = None
    batch: text(100) | None = None
    expires_on: date | None = None
    reason: text(500, 3) | None = None

    @model_validator(mode="after")
    def signed(self):
        if self.quantity == 0 or (self.kind != "adjust" and self.quantity < 0):
            raise ValueError("invalid_quantity")
        if self.kind in ("writeoff", "adjust") and not self.reason:
            raise ValueError("reason_required")
        return self


class LabIn(Strict):
    patient_id: uuid.UUID
    branch_id: uuid.UUID
    partner: text(200)
    description: text(1000)
    tooth: Tooth | None = None
    cost: Money = Decimal(0)
    due_date: date


class LabStatusIn(Strict):
    status: Literal["in_progress", "received", "delivered", "cancelled"]


class TaskIn(Strict):
    category: Literal["confirm", "missed", "treatment", "return", "plan", "debt", "other"] = "other"
    patient_id: uuid.UUID
    title: text(300)
    due_date: date
