from fastapi import APIRouter, Depends, Query, status, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
import database, schemas, services, auth, models

router = APIRouter(prefix="/doctors", tags=["Doctors"])

@router.get("", response_model=schemas.PaginatedResponse[schemas.DoctorResponse])
def read_doctors(
    skip: int = Query(0, ge=0, description="Page offset"),
    limit: int = Query(10, ge=1, le=100, description="Limit per page"),
    specialization: Optional[str] = Query(None, description="Filter by specialization"),
    is_active: Optional[bool] = Query(None, description="Filter by active status"),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    doctors, total = services.get_doctors(db, skip=skip, limit=limit, specialization=specialization, is_active=is_active)
    return {
        "total_records": total,
        "current_page": (skip // limit) + 1,
        "limit_per_page": limit,
        "data": doctors
    }

@router.get("/{doctor_id}", response_model=schemas.DoctorResponse)
def read_doctor(doctor_id: int, db: Session = Depends(database.get_db), current_user: models.User = Depends(auth.get_current_user)):
    doctor = services.get_doctor(db, doctor_id)
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found")
    return doctor

@router.get("/{doctor_id}/patients", response_model=List[schemas.PatientResponse])
def read_doctor_patients(doctor_id: int, db: Session = Depends(database.get_db), current_user: models.User = Depends(auth.get_current_user)):
    # Doctor can view only their assigned patients (if they are a doctor)
    if current_user.role == models.Role.doctor:
        # Check if the doctor_id matches their profile
        if not current_user.doctor_profile or current_user.doctor_profile.id != doctor_id:
            raise HTTPException(status_code=403, detail="Not authorized to view these patients")
            
    return services.get_patients_by_doctor(db, doctor_id)

@router.get("/{doctor_id}/appointments", response_model=List[schemas.AppointmentResponse])
def read_doctor_appointments(doctor_id: int, db: Session = Depends(database.get_db), current_user: models.User = Depends(auth.get_current_user)):
    if current_user.role == models.Role.doctor:
        if not current_user.doctor_profile or current_user.doctor_profile.id != doctor_id:
            raise HTTPException(status_code=403, detail="Not authorized to view these appointments")
            
    return services.get_appointments_by_doctor(db, doctor_id)

@router.post("", response_model=schemas.DoctorResponse, status_code=status.HTTP_201_CREATED)
def create_doctor(
    doctor: schemas.DoctorCreate, 
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.RoleChecker([models.Role.admin]))
):
    return services.create_doctor(db, doctor, current_user)

@router.put("/{doctor_id}", response_model=schemas.DoctorResponse)
def update_doctor(
    doctor_id: int, 
    doctor: schemas.DoctorUpdate, 
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.RoleChecker([models.Role.admin]))
):
    return services.update_doctor(db, doctor_id, doctor, current_user)

@router.patch("/{doctor_id}", response_model=schemas.DoctorResponse)
def patch_doctor(
    doctor_id: int, 
    doctor: schemas.DoctorUpdate, 
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.RoleChecker([models.Role.admin]))
):
    return services.update_doctor(db, doctor_id, doctor, current_user)

@router.delete("/{doctor_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_doctor(
    doctor_id: int, 
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.RoleChecker([models.Role.admin]))
):
    services.delete_doctor(db, doctor_id, current_user)
