import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from database import get_db
from schemas import (ConsentIn, MedicalEntryIn, AllergyIn, AllergyOut, ArchiveIn, PatientCreate, PatientOut, PatientPage,
                     PatientUpdate, RetractIn)
from services import patients
from services.access import Principal, require

router = APIRouter(prefix="/patients", tags=["patients"])


@router.get("", response_model=PatientPage)
def list_patients(q: str = Query("", max_length=100), archived: bool = False,
                  page: int = Query(1, ge=1, le=100_000), page_size: int = Query(20, ge=1, le=100),
                  branch_id: uuid.UUID | None = None, registered_from: date | None = None,
                  sort: str = Query("name", pattern="^(name|new|card)$"),
                  principal: Principal = Depends(require("patients.view")),
                  db: Session = Depends(get_db)):
    items, total = patients.search(db, principal, q, archived, page, page_size, branch_id,
                                   registered_from, sort)
    return {"items": patients.with_activity(db, principal, items), "total": total,
            "page": page, "page_size": page_size}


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


@router.get("/{patient_id}/record")
def record(patient_id: uuid.UUID, principal: Principal = Depends(require("medical.view")),
           db: Session = Depends(get_db)):
    return patients.entries(db, principal, patient_id)


@router.post("/{patient_id}/record", status_code=201)
def add_record(patient_id: uuid.UUID, data: MedicalEntryIn,
               principal: Principal = Depends(require("medical.edit")),
               db: Session = Depends(get_db)):
    return patients.add_entry(db, principal, patient_id, data)


@router.post("/record/{entry_id}/retract", status_code=204)
def retract_record(entry_id: uuid.UUID, data: RetractIn,
                   principal: Principal = Depends(require("medical.edit")),
                   db: Session = Depends(get_db)):
    patients.withdraw(db, principal, "medical_entries", entry_id, data.reason)


@router.get("/{patient_id}/consents")
def consents(patient_id: uuid.UUID, principal: Principal = Depends(require("patients.view")),
             db: Session = Depends(get_db)):
    return patients.consents(db, principal, patient_id)


@router.post("/{patient_id}/consents", status_code=201)
def add_consent(patient_id: uuid.UUID, data: ConsentIn,
                principal: Principal = Depends(require("patients.edit")),
                db: Session = Depends(get_db)):
    return patients.add_consent(db, principal, patient_id, data)


@router.post("/consents/{consent_id}/revoke", status_code=204)
def revoke_consent(consent_id: uuid.UUID, data: RetractIn,
                   principal: Principal = Depends(require("patients.edit")),
                   db: Session = Depends(get_db)):
    patients.withdraw(db, principal, "patient_consents", consent_id, data.reason)


@router.get("/{patient_id}/activity")
def activity(patient_id: uuid.UUID, principal: Principal = Depends(require("audit.view")),
             db: Session = Depends(get_db)):
    return patients.activity(db, principal, patient_id)
