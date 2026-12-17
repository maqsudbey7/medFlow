import uuid
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db
from schemas import (AppointmentCreate, AppointmentOut, DoctorIn, DoctorOut, HistoryOut, Interval,
                     RescheduleIn, RoomIn, RoomOut, ScheduleIn, StatusIn, TimeOffIn, TimeOffOut)
from services import scheduling
from services.access import Principal, require

router = APIRouter(tags=["scheduling"])

VIEW = require("appointments.view")
MANAGE = require("appointments.manage")
SETUP = require("schedule.manage")


@router.get("/doctors", response_model=list[DoctorOut])
def doctors(principal: Principal = Depends(VIEW), db: Session = Depends(get_db)):
    return scheduling.list_doctors(db)


@router.post("/doctors", response_model=DoctorOut, status_code=201)
def create_doctor(data: DoctorIn, principal: Principal = Depends(SETUP),
                  db: Session = Depends(get_db)):
    return scheduling.save_doctor(db, principal, data)


@router.put("/doctors/{doctor_id}", response_model=DoctorOut)
def update_doctor(doctor_id: uuid.UUID, data: DoctorIn, principal: Principal = Depends(SETUP),
                  db: Session = Depends(get_db)):
    return scheduling.save_doctor(db, principal, data, doctor_id)


def _intervals(rows) -> list[dict]:
    return [{"weekday": r.weekday, "start_time": r.start_time, "end_time": r.end_time}
            for r in rows]


@router.get("/doctors/{doctor_id}/schedule", response_model=list[Interval])
def schedule(doctor_id: uuid.UUID, branch_id: uuid.UUID, principal: Principal = Depends(VIEW),
             db: Session = Depends(get_db)):
    return _intervals(scheduling.get_schedule(db, principal, doctor_id, branch_id))


@router.put("/doctors/{doctor_id}/schedule", response_model=list[Interval])
def set_schedule(doctor_id: uuid.UUID, data: ScheduleIn, principal: Principal = Depends(SETUP),
                 db: Session = Depends(get_db)):
    return _intervals(scheduling.set_schedule(db, principal, doctor_id, data))


@router.get("/doctors/{doctor_id}/time-off", response_model=list[TimeOffOut])
def time_off(doctor_id: uuid.UUID, principal: Principal = Depends(VIEW),
             db: Session = Depends(get_db)):
    return scheduling.list_time_off(db, principal, doctor_id)


@router.post("/doctors/{doctor_id}/time-off", response_model=TimeOffOut, status_code=201)
def add_time_off(doctor_id: uuid.UUID, data: TimeOffIn, principal: Principal = Depends(SETUP),
                 db: Session = Depends(get_db)):
    return scheduling.add_time_off(db, principal, doctor_id, data)


@router.post("/time-off/{time_off_id}/cancel", status_code=204)
def cancel_time_off(time_off_id: uuid.UUID, principal: Principal = Depends(SETUP),
                    db: Session = Depends(get_db)):
    scheduling.cancel_time_off(db, principal, time_off_id)


@router.get("/rooms", response_model=list[RoomOut])
def rooms(principal: Principal = Depends(VIEW), db: Session = Depends(get_db)):
    return scheduling.list_rooms(db, principal)


@router.post("/rooms", response_model=RoomOut, status_code=201)
def create_room(data: RoomIn, principal: Principal = Depends(SETUP),
                db: Session = Depends(get_db)):
    return scheduling.save_room(db, principal, data)


@router.put("/rooms/{room_id}", response_model=RoomOut)
def update_room(room_id: uuid.UUID, data: RoomIn, principal: Principal = Depends(SETUP),
                db: Session = Depends(get_db)):
    return scheduling.save_room(db, principal, data, room_id)


@router.get("/appointments", response_model=list[AppointmentOut])
def appointments(date_from: date | None = None, date_to: date | None = None,
                 branch_id: uuid.UUID | None = None, doctor_id: uuid.UUID | None = None,
                 patient_id: uuid.UUID | None = None, principal: Principal = Depends(VIEW),
                 db: Session = Depends(get_db)):
    start = date_from or date.today()
    return scheduling.list_appointments(db, principal, start, date_to or start, branch_id,
                                        doctor_id, patient_id)


@router.post("/appointments", response_model=AppointmentOut, status_code=201)
def create(data: AppointmentCreate, principal: Principal = Depends(MANAGE),
           db: Session = Depends(get_db)):
    return scheduling.create(db, principal, data)


@router.post("/appointments/{appointment_id}/reschedule", response_model=AppointmentOut)
def reschedule(appointment_id: uuid.UUID, data: RescheduleIn,
               principal: Principal = Depends(MANAGE), db: Session = Depends(get_db)):
    return scheduling.reschedule(db, principal, appointment_id, data)


@router.post("/appointments/{appointment_id}/status", response_model=AppointmentOut)
def status(appointment_id: uuid.UUID, data: StatusIn, principal: Principal = Depends(MANAGE),
           db: Session = Depends(get_db)):
    return scheduling.change_status(db, principal, appointment_id, data)


@router.get("/appointments/{appointment_id}/history", response_model=list[HistoryOut])
def history(appointment_id: uuid.UUID, principal: Principal = Depends(VIEW),
            db: Session = Depends(get_db)):
    return scheduling.history(db, principal, appointment_id)
