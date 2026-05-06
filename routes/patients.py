from fastapi import APIRouter, Depends, Query, status, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
import database, schemas, services, auth, models

router = APIRouter(prefix="/patients", tags=["Patients"])

def check_patient_access(patient, current_user: models.User):
    if current_user.role == models.Role.doctor:
        if not current_user.doctor_profile or patient.doctor_id != current_user.doctor_profile.id:
            raise HTTPException(status_code=403, detail="Not authorized to access this patient")

@router.get("", response_model=schemas.PaginatedResponse[schemas.PatientResponse])
def read_patients(
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    age_gt: Optional[int] = Query(None, description="Filter patients older than this age"),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    if current_user.role == models.Role.admin:
        patients, total = services.get_patients(db, skip=skip, limit=limit, age_gt=age_gt)
    else:
        # Doctor viewing patients - redirect to doctor's patients conceptually
        if not current_user.doctor_profile:
             return {"total_records": 0, "current_page": 1, "limit_per_page": limit, "data": []}
        all_patients = services.get_patients_by_doctor(db, current_user.doctor_profile.id)
        if age_gt:
            all_patients = [p for p in all_patients if p.age > age_gt]
        total = len(all_patients)
        patients = all_patients[skip:skip+limit]
        
    return {
        "total_records": total,
        "current_page": (skip // limit) + 1,
        "limit_per_page": limit,
        "data": patients
    }

@router.get("/{patient_id}", response_model=schemas.PatientResponse)
def read_patient(patient_id: int, db: Session = Depends(database.get_db), current_user: models.User = Depends(auth.get_current_user)):
    patient = services.get_patient(db, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    check_patient_access(patient, current_user)
    return patient

@router.get("/{patient_id}/appointments", response_model=List[schemas.AppointmentResponse])
def read_patient_appointments(patient_id: int, db: Session = Depends(database.get_db), current_user: models.User = Depends(auth.get_current_user)):
    patient = services.get_patient(db, patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    check_patient_access(patient, current_user)
    return services.get_appointments_by_patient(db, patient_id)

@router.post("", response_model=schemas.PatientResponse, status_code=status.HTTP_201_CREATED)
def create_patient(
    patient: schemas.PatientCreate, 
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    # If doctor creates, ensure they are assigning to themselves
    if current_user.role == models.Role.doctor:
        if not current_user.doctor_profile or patient.doctor_id != current_user.doctor_profile.id:
            raise HTTPException(status_code=403, detail="Can only create patients assigned to yourself")
    return services.create_patient(db, patient, current_user)

@router.put("/{patient_id}", response_model=schemas.PatientResponse)
def update_patient(
    patient_id: int, 
    patient: schemas.PatientUpdate, 
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    db_patient = services.get_patient(db, patient_id)
    if not db_patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    check_patient_access(db_patient, current_user)
    
    if current_user.role == models.Role.doctor and patient.doctor_id is not None and patient.doctor_id != current_user.doctor_profile.id:
         raise HTTPException(status_code=403, detail="Cannot reassign patient to another doctor")
         
    return services.update_patient(db, patient_id, patient, current_user)

@router.patch("/{patient_id}", response_model=schemas.PatientResponse)
def patch_patient(
    patient_id: int, 
    patient: schemas.PatientUpdate, 
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    db_patient = services.get_patient(db, patient_id)
    if not db_patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    check_patient_access(db_patient, current_user)
    
    if current_user.role == models.Role.doctor and patient.doctor_id is not None and patient.doctor_id != current_user.doctor_profile.id:
         raise HTTPException(status_code=403, detail="Cannot reassign patient to another doctor")

    return services.update_patient(db, patient_id, patient, current_user)

@router.delete("/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_patient(
    patient_id: int, 
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.RoleChecker([models.Role.admin]))
):
    services.delete_patient(db, patient_id, current_user)
