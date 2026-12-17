import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from database import get_db
from schemas.operations import (AllocateIn, ConditionIn, ExpenseIn, InvoiceIn, ItemIn, LabIn,
                                LabStatusIn, MovementIn, PaymentIn, PlanDecisionIn, PlanIn,
                                ProgressIn, ReasonIn, RefundIn, ServiceIn, ShiftCloseIn,
                                ShiftOpenIn, TaskIn, ToothIn)
from services import clinical, finance, operations
from services.access import Principal, require

router = APIRouter()


def who(permission: str):
    return Depends(require(permission))


DB = Depends(get_db)


# catalog and clinical
@router.get("/services")
def services(p: Principal = who("services.view"), db: Session = DB):
    return clinical.list_services(db)


@router.post("/services", status_code=201)
def add_service(data: ServiceIn, p: Principal = who("services.manage"), db: Session = DB):
    return clinical.save_service(db, p, data)


@router.put("/services/{service_id}")
def edit_service(service_id: uuid.UUID, data: ServiceIn, p: Principal = who("services.manage"),
                 db: Session = DB):
    return clinical.save_service(db, p, data, service_id)


@router.get("/dental-conditions")
def conditions(p: Principal = who("medical.view"), db: Session = DB):
    return clinical.list_conditions(db)


@router.post("/dental-conditions", status_code=201)
def add_condition(data: ConditionIn, p: Principal = who("services.manage"), db: Session = DB):
    return clinical.add_condition(db, p, data)


@router.get("/patients/{patient_id}/teeth")
def teeth(patient_id: uuid.UUID, p: Principal = who("medical.view"), db: Session = DB):
    return clinical.chart(db, p, patient_id)


@router.post("/patients/{patient_id}/teeth", status_code=201)
def add_tooth(patient_id: uuid.UUID, data: ToothIn, p: Principal = who("medical.edit"),
              db: Session = DB):
    return clinical.add_tooth(db, p, patient_id, data)


@router.post("/teeth/{record_id}/retract", status_code=204)
def retract_tooth(record_id: uuid.UUID, data: ReasonIn, p: Principal = who("medical.edit"),
                  db: Session = DB):
    clinical.retract_tooth(db, p, record_id, data.reason)


@router.get("/patients/{patient_id}/plans")
def plans(patient_id: uuid.UUID, p: Principal = who("medical.view"), db: Session = DB):
    return clinical.plans(db, p, patient_id)


@router.post("/patients/{patient_id}/plans", status_code=201)
def add_plan(patient_id: uuid.UUID, data: PlanIn, p: Principal = who("medical.edit"),
             db: Session = DB):
    return clinical.create_plan(db, p, patient_id, data)


@router.post("/plans/{plan_id}/decision", status_code=204)
def decide(plan_id: uuid.UUID, data: PlanDecisionIn, p: Principal = who("medical.edit"),
           db: Session = DB):
    clinical.decide_plan(db, p, plan_id, data)


@router.post("/treatment-items/{item_id}/status", status_code=204)
def progress(item_id: uuid.UUID, data: ProgressIn, p: Principal = who("medical.edit"),
             db: Session = DB):
    clinical.progress_item(db, p, item_id, data.status)


# finance
@router.get("/patients/{patient_id}/account")
def account(patient_id: uuid.UUID, p: Principal = who("finance.view"), db: Session = DB):
    return finance.account(db, p, patient_id)


@router.get("/patients/{patient_id}/billable")
def billable(patient_id: uuid.UUID, p: Principal = who("finance.collect"), db: Session = DB):
    return finance.billable(db, p, patient_id)


@router.post("/invoices", status_code=201)
def add_invoice(data: InvoiceIn, p: Principal = who("finance.collect"), db: Session = DB):
    return finance.create_invoice(db, p, data)


@router.post("/invoices/{invoice_id}/void", status_code=204)
def void(invoice_id: uuid.UUID, data: ReasonIn, p: Principal = who("finance.approve"),
         db: Session = DB):
    finance.void_invoice(db, p, invoice_id, data.reason)


@router.post("/payments", status_code=201)
def pay(data: PaymentIn, p: Principal = who("finance.collect"), db: Session = DB):
    return finance.pay(db, p, data)


@router.post("/payments/{payment_id}/allocate", status_code=204)
def allocate(payment_id: uuid.UUID, data: AllocateIn, p: Principal = who("finance.collect"),
             db: Session = DB):
    finance.use_advance(db, p, payment_id, data.invoice_id)


@router.post("/refunds", status_code=201)
def refund(data: RefundIn, p: Principal = who("finance.approve"), db: Session = DB):
    return finance.refund(db, p, data)


@router.get("/cash-shifts")
def shifts(branch_id: uuid.UUID, p: Principal = who("finance.view"), db: Session = DB):
    return finance.shifts(db, p, branch_id)


@router.post("/cash-shifts", status_code=201)
def open_shift(data: ShiftOpenIn, p: Principal = who("finance.collect"), db: Session = DB):
    return finance.open_shift(db, p, data)


@router.post("/cash-shifts/{shift_id}/close", status_code=204)
def close_shift(shift_id: uuid.UUID, data: ShiftCloseIn, p: Principal = who("finance.collect"),
                db: Session = DB):
    finance.close_shift(db, p, shift_id, data.counted_amount, data.difference_reason)


@router.get("/expenses")
def expenses(branch_id: uuid.UUID, p: Principal = who("finance.view"), db: Session = DB):
    return finance.expenses(db, p, branch_id)


@router.post("/expenses", status_code=201)
def add_expense(data: ExpenseIn, p: Principal = who("finance.collect"), db: Session = DB):
    return finance.add_expense(db, p, data)


@router.post("/expenses/{expense_id}/reverse", status_code=204)
def reverse(expense_id: uuid.UUID, data: ReasonIn, p: Principal = who("finance.approve"),
            db: Session = DB):
    finance.reverse_expense(db, p, expense_id, data.reason)


# inventory, laboratory, follow-ups, reports
@router.get("/stock")
def stock(branch_id: uuid.UUID, p: Principal = who("inventory.view"), db: Session = DB):
    return operations.stock(db, p, branch_id)


@router.get("/stock-movements")
def movements(branch_id: uuid.UUID, p: Principal = who("inventory.view"), db: Session = DB):
    return operations.movements(db, p, branch_id)


@router.post("/inventory-items", status_code=201)
def add_item(data: ItemIn, p: Principal = who("inventory.manage"), db: Session = DB):
    return operations.save_item(db, p, data)


@router.put("/inventory-items/{item_id}")
def edit_item(item_id: uuid.UUID, data: ItemIn, p: Principal = who("inventory.manage"),
              db: Session = DB):
    return operations.save_item(db, p, data, item_id)


@router.post("/stock-movements", status_code=201)
def add_movement(data: MovementIn, p: Principal = who("inventory.view"), db: Session = DB):
    return operations.move(db, p, data)


@router.get("/lab-orders")
def lab(p: Principal = who("lab.view"), db: Session = DB):
    return operations.lab_orders(db, p)


@router.get("/lab-orders/patients")
def lab_patient_search(q: str = Query(min_length=2, max_length=100),
                       p: Principal = who("lab.manage"), db: Session = DB):
    return operations.lab_patients(db, p, q.strip())


@router.post("/lab-orders", status_code=201)
def add_lab(data: LabIn, p: Principal = who("lab.manage"), db: Session = DB):
    return operations.add_lab_order(db, p, data)


@router.post("/lab-orders/{order_id}/status", status_code=204)
def lab_status(order_id: uuid.UUID, data: LabStatusIn, p: Principal = who("lab.manage"),
               db: Session = DB):
    operations.lab_status(db, p, order_id, data.status)


@router.get("/reminders")
def reminders(p: Principal = who("appointments.view"), db: Session = DB):
    return operations.reminders(db, p)


@router.post("/tasks", status_code=201)
def add_task(data: TaskIn, p: Principal = who("appointments.manage"), db: Session = DB):
    return operations.add_task(db, p, data)


@router.post("/tasks/{task_id}/done", status_code=204)
def done(task_id: uuid.UUID, p: Principal = who("appointments.manage"), db: Session = DB):
    operations.complete_task(db, p, task_id)


@router.get("/reports")
def report(date_from: date, date_to: date, branch_id: uuid.UUID | None = None,
           p: Principal = who("reports.view"), db: Session = DB):
    return operations.report(db, p, date_from, date_to, branch_id)
