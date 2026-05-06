from fastapi import APIRouter, Depends, Query, status, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
import database, schemas, services, auth, models

router = APIRouter(prefix="/appointments", tags=["Appointments"])

def check_appointment_access(appointment, current_user: models.User):
    if current_user.role == models.Role.doctor:
        if not current_user.doctor_profile or appointment.doctor_id != current_user.doctor_profile.id:
            raise HTTPException(status_code=403, detail="Not authorized to access this appointment")

@router.get("", response_model=schemas.PaginatedResponse[schemas.AppointmentResponse])
def read_appointments(
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    if current_user.role == models.Role.admin:
        appointments, total = services.get_appointments(db, skip=skip, limit=limit)
    else:
        if not current_user.doctor_profile:
             return {"total_records": 0, "current_page": 1, "limit_per_page": limit, "data": []}
        all_appointments = services.get_appointments_by_doctor(db, current_user.doctor_profile.id)
        total = len(all_appointments)
        appointments = all_appointments[skip:skip+limit]
        
    return {
        "total_records": total,
        "current_page": (skip // limit) + 1,
        "limit_per_page": limit,
        "data": appointments
    }

@router.get("/{appointment_id}", response_model=schemas.AppointmentResponse)
def read_appointment(appointment_id: int, db: Session = Depends(database.get_db), current_user: models.User = Depends(auth.get_current_user)):
    appointment = services.get_appointment(db, appointment_id)
    if not appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
    check_appointment_access(appointment, current_user)
    return appointment

@router.post("", response_model=schemas.AppointmentResponse, status_code=status.HTTP_201_CREATED)
def create_appointment(
    appointment: schemas.AppointmentCreate, 
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    if current_user.role == models.Role.doctor:
        if not current_user.doctor_profile or appointment.doctor_id != current_user.doctor_profile.id:
            raise HTTPException(status_code=403, detail="Can only create appointments for yourself")
    return services.create_appointment(db, appointment, current_user)

@router.put("/{appointment_id}", response_model=schemas.AppointmentResponse)
def update_appointment(
    appointment_id: int, 
    appointment: schemas.AppointmentUpdate, 
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    db_appointment = services.get_appointment(db, appointment_id)
    if not db_appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
    check_appointment_access(db_appointment, current_user)
    
    if current_user.role == models.Role.doctor and appointment.doctor_id is not None and appointment.doctor_id != current_user.doctor_profile.id:
         raise HTTPException(status_code=403, detail="Cannot reassign appointment to another doctor")
         
    return services.update_appointment(db, appointment_id, appointment, current_user)

@router.delete("/{appointment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_appointment(
    appointment_id: int, 
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    db_appointment = services.get_appointment(db, appointment_id)
    if not db_appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
    check_appointment_access(db_appointment, current_user)
    services.delete_appointment(db, appointment_id, current_user)
