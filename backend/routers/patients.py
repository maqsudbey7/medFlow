import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from database import get_db
from schemas import (AllergyIn, AllergyOut, ArchiveIn, PatientCreate, PatientOut, PatientPage,
                     PatientUpdate, RetractIn)
from services import patients
from services.access import Principal, require

router = APIRouter(prefix="/patients", tags=["patients"])


@router.get("", response_model=PatientPage)
def list_patients(q: str = Query("", max_length=100), archived: bool = False,
                  page: int = Query(1, ge=1, le=100_000), page_size: int = Query(20, ge=1, le=100),
                  principal: Principal = Depends(require("patients.view")),
                  db: Session = Depends(get_db)):
    items, total = patients.search(db, principal, q, archived, page, page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.post("", response_model=PatientOut, status_code=201)
def create(data: PatientCreate, principal: Principal = Depends(require("patients.create")),
           db: Session = Depends(get_db)):
    return patients.create(db, principal, data)


@router.get("/{patient_id}", response_model=PatientOut)
def read(patient_id: uuid.UUID, principal: Principal = Depends(require("patients.view")),
         db: Session = Depends(get_db)):
    return patients.get(db, principal, patient_id)


@router.put("/{patient_id}", response_model=PatientOut)
def edit(patient_id: uuid.UUID, data: PatientUpdate,
         principal: Principal = Depends(require("patients.edit")), db: Session = Depends(get_db)):
    return patients.edit(db, principal, patient_id, data)


@router.post("/{patient_id}/archive", response_model=PatientOut)
def archive(patient_id: uuid.UUID, data: ArchiveIn,
            principal: Principal = Depends(require("patients.archive")),
            db: Session = Depends(get_db)):
    return patients.set_archived(db, principal, patient_id, data.archived, data.version)


@router.get("/{patient_id}/allergies", response_model=list[AllergyOut])
def allergies(patient_id: uuid.UUID, principal: Principal = Depends(require("medical.view")),
              db: Session = Depends(get_db)):
    return patients.list_allergies(db, principal, patient_id)


@router.post("/{patient_id}/allergies", response_model=AllergyOut, status_code=201)
def add_allergy(patient_id: uuid.UUID, data: AllergyIn,
                principal: Principal = Depends(require("medical.edit")),
                db: Session = Depends(get_db)):
    return patients.add_allergy(db, principal, patient_id, data)


@router.post("/{patient_id}/allergies/{allergy_id}/retract", response_model=AllergyOut)
def retract(patient_id: uuid.UUID, allergy_id: uuid.UUID, data: RetractIn,
            principal: Principal = Depends(require("medical.edit")),
            db: Session = Depends(get_db)):
    return patients.retract_allergy(db, principal, patient_id, allergy_id, data.reason)
