from sqlalchemy.orm import Session, joinedload
from sqlalchemy import exc, or_, and_
from fastapi import HTTPException, status
import models, schemas, auth
from typing import Optional
from datetime import datetime

# ---- User Services ----

def get_user_by_email(db: Session, email: str):
    return db.query(models.User).filter(models.User.email == email).first()

def create_user(db: Session, user: schemas.UserCreate):
    db_user = get_user_by_email(db, email=user.email)
    if db_user:
        raise HTTPException(status_code=400, detail="Email already registered")
        
    hashed_password = auth.get_password_hash(user.password)
    db_user = models.User(
        email=user.email,
        hashed_password=hashed_password,
        role=user.role
    )
    db.add(db_user)
    try:
        db.commit()
        db.refresh(db_user)
        return db_user
    except exc.IntegrityError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Database integrity error: {str(e.orig)}")

# ---- Doctors Services ----

def get_doctor(db: Session, doctor_id: int):
    return db.query(models.Doctor).filter(models.Doctor.id == doctor_id, models.Doctor.is_active == True).first()

def get_doctors(db: Session, skip: int = 0, limit: int = 10, specialization: Optional[str] = None, is_active: Optional[bool] = None):
    query = db.query(models.Doctor)
    if is_active is not None:
        query = query.filter(models.Doctor.is_active == is_active)
    else:
        query = query.filter(models.Doctor.is_active == True)
        
    if specialization:
        query = query.filter(models.Doctor.specialization.ilike(f"%{specialization}%"))
        
    total = query.count()
    doctors = query.offset(skip).limit(limit).all()
    return doctors, total

def create_doctor(db: Session, doctor: schemas.DoctorCreate, current_user: Optional[models.User] = None):
    # Create user first
    user_data = schemas.UserCreate(email=doctor.email, password=doctor.password, role=models.Role.doctor)
    new_user = create_user(db, user_data)
    
    creator_id = current_user.id if current_user else new_user.id
    
    db_doctor = models.Doctor(
        name=doctor.name,
        phone=doctor.phone,
        specialization=doctor.specialization,
        user_id=new_user.id,
        created_by=creator_id,
        updated_by=creator_id
    )
    db.add(db_doctor)
    try:
        db.commit()
        db.refresh(db_doctor)
        return db_doctor
    except exc.IntegrityError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Database integrity error: {str(e.orig)}")

def update_doctor(db: Session, doctor_id: int, doctor_update: schemas.DoctorUpdate, current_user: models.User):
    db_doctor = get_doctor(db, doctor_id)
    if not db_doctor:
        raise HTTPException(status_code=404, detail="Doctor not found")
        
    update_data = doctor_update.model_dump(exclude_unset=True)
    
    for key, value in update_data.items():
        setattr(db_doctor, key, value)
    
    db_doctor.updated_by = current_user.id
        
    try:
        db.commit()
        db.refresh(db_doctor)
        return db_doctor
    except exc.IntegrityError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Database integrity error: {str(e.orig)}")

def delete_doctor(db: Session, doctor_id: int, current_user: models.User):
    db_doctor = get_doctor(db, doctor_id)
    if not db_doctor:
        raise HTTPException(status_code=404, detail="Doctor not found")
        
    db_doctor.is_active = False
    db_doctor.updated_by = current_user.id
    try:
        db.commit()
        db.refresh(db_doctor)
        return db_doctor
    except exc.IntegrityError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Database integrity error: {str(e.orig)}")

# ---- Patients Services ----

def get_patient(db: Session, patient_id: int):
    # Optimize query with joinedload to avoid N+1 if we access doctor
    return db.query(models.Patient).options(joinedload(models.Patient.doctor)).filter(models.Patient.id == patient_id, models.Patient.is_active == True).first()

def get_patients(db: Session, skip: int = 0, limit: int = 10, age_gt: Optional[int] = None):
    query = db.query(models.Patient).filter(models.Patient.is_active == True)
    
    if age_gt is not None:
        query = query.filter(models.Patient.age > age_gt)
        
    total = query.count()
    patients = query.options(joinedload(models.Patient.doctor)).offset(skip).limit(limit).all()
    return patients, total

def get_patients_by_doctor(db: Session, doctor_id: int):
    doctor = get_doctor(db, doctor_id)
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor not found")
    return db.query(models.Patient).filter(models.Patient.doctor_id == doctor_id, models.Patient.is_active == True).all()

def create_patient(db: Session, patient: schemas.PatientCreate, current_user: models.User):
    doctor = get_doctor(db, patient.doctor_id)
    if not doctor:
        raise HTTPException(status_code=404, detail="Assigned doctor does not exist or is inactive")
        
    db_patient = models.Patient(
        **patient.model_dump(),
        created_by=current_user.id,
        updated_by=current_user.id
    )
    db.add(db_patient)
    try:
        db.commit()
        db.refresh(db_patient)
        return db_patient
    except exc.IntegrityError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Database integrity error: {str(e.orig)}")

def update_patient(db: Session, patient_id: int, patient_update: schemas.PatientUpdate, current_user: models.User):
    db_patient = get_patient(db, patient_id)
    if not db_patient:
        raise HTTPException(status_code=404, detail="Patient not found")
        
    update_data = patient_update.model_dump(exclude_unset=True)
    
    if 'doctor_id' in update_data and update_data['doctor_id'] is not None:
        doctor = get_doctor(db, update_data['doctor_id'])
        if not doctor:
            raise HTTPException(status_code=404, detail="Assigned doctor does not exist or is inactive")

    for key, value in update_data.items():
        setattr(db_patient, key, value)
        
    db_patient.updated_by = current_user.id
    try:
        db.commit()
        db.refresh(db_patient)
        return db_patient
    except exc.IntegrityError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Database integrity error: {str(e.orig)}")

def delete_patient(db: Session, patient_id: int, current_user: models.User):
    db_patient = get_patient(db, patient_id)
    if not db_patient:
        raise HTTPException(status_code=404, detail="Patient not found")
        
    db_patient.is_active = False
    db_patient.updated_by = current_user.id
    try:
        db.commit()
        db.refresh(db_patient)
        return db_patient
    except exc.IntegrityError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Database integrity error: {str(e.orig)}")

# ---- Appointment Services ----

def get_appointment(db: Session, appointment_id: int):
    return db.query(models.Appointment).filter(models.Appointment.id == appointment_id).first()

def get_appointments(db: Session, skip: int = 0, limit: int = 10):
    total = db.query(models.Appointment).count()
    appointments = db.query(models.Appointment).options(joinedload(models.Appointment.doctor), joinedload(models.Appointment.patient)).offset(skip).limit(limit).all()
    return appointments, total

def get_appointments_by_doctor(db: Session, doctor_id: int):
    return db.query(models.Appointment).filter(models.Appointment.doctor_id == doctor_id).all()

def get_appointments_by_patient(db: Session, patient_id: int):
    return db.query(models.Appointment).filter(models.Appointment.patient_id == patient_id).all()

def create_appointment(db: Session, appointment: schemas.AppointmentCreate, current_user: models.User):
    doctor = get_doctor(db, appointment.doctor_id)
    if not doctor:
        raise HTTPException(status_code=404, detail="Doctor does not exist or is inactive")
        
    patient = get_patient(db, appointment.patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail="Patient does not exist or is inactive")
        
    # Check for overlapping appointments
    # Assuming appointments are 1 hour long for simplicity
    from datetime import timedelta
    start_time = appointment.appointment_date
    lower_bound = start_time - timedelta(hours=1)
    upper_bound = start_time + timedelta(hours=1)
    
    overlapping = db.query(models.Appointment).filter(
        models.Appointment.doctor_id == appointment.doctor_id,
        models.Appointment.status != models.Status.cancelled,
        models.Appointment.appointment_date > lower_bound,
        models.Appointment.appointment_date < upper_bound
    ).first()
    
    if overlapping:
        raise HTTPException(status_code=400, detail="Doctor already has an appointment at this time")
        
    db_appointment = models.Appointment(
        **appointment.model_dump(),
        created_by=current_user.id,
        updated_by=current_user.id
    )
    db.add(db_appointment)
    try:
        db.commit()
        db.refresh(db_appointment)
        return db_appointment
    except exc.IntegrityError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Database integrity error: {str(e.orig)}")

def update_appointment(db: Session, appointment_id: int, appointment_update: schemas.AppointmentUpdate, current_user: models.User):
    db_appointment = get_appointment(db, appointment_id)
    if not db_appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
        
    update_data = appointment_update.model_dump(exclude_unset=True)
    
    for key, value in update_data.items():
        setattr(db_appointment, key, value)
        
    db_appointment.updated_by = current_user.id
    try:
        db.commit()
        db.refresh(db_appointment)
        return db_appointment
    except exc.IntegrityError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Database integrity error: {str(e.orig)}")

def delete_appointment(db: Session, appointment_id: int, current_user: models.User):
    db_appointment = get_appointment(db, appointment_id)
    if not db_appointment:
        raise HTTPException(status_code=404, detail="Appointment not found")
        
    db.delete(db_appointment)
    try:
        db.commit()
    except exc.IntegrityError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Database integrity error: {str(e.orig)}")

# ---- Billing Services ----

def get_billing(db: Session, billing_id: int):
    return db.query(models.Billing).filter(models.Billing.id == billing_id).first()

def get_billings(db: Session, skip: int = 0, limit: int = 10, payment_status: Optional[models.PaymentStatus] = None, doctor_id: Optional[int] = None, patient_id: Optional[int] = None):
    query = db.query(models.Billing)
    if payment_status:
        query = query.filter(models.Billing.payment_status == payment_status)
    if doctor_id:
        query = query.filter(models.Billing.doctor_id == doctor_id)
    if patient_id:
        query = query.filter(models.Billing.patient_id == patient_id)
    total = query.count()
    billings = query.offset(skip).limit(limit).all()
    return billings, total

def create_billing(db: Session, billing: schemas.BillingCreate, current_user: models.User):
    # Verify doctor and patient exist and are active
    doctor = get_doctor(db, billing.doctor_id)
    if not doctor:
        raise HTTPException(status_code=400, detail="Doctor does not exist or is inactive")
        
    patient = get_patient(db, billing.patient_id)
    if not patient:
        raise HTTPException(status_code=400, detail="Patient does not exist or is inactive")

    # If appointment is provided, verify it belongs to doctor and patient, and is not cancelled
    if billing.appointment_id:
        appointment = get_appointment(db, billing.appointment_id)
        if not appointment:
            raise HTTPException(status_code=400, detail="Appointment does not exist")
        if appointment.doctor_id != billing.doctor_id or appointment.patient_id != billing.patient_id:
            raise HTTPException(status_code=400, detail="Appointment does not match doctor and patient")
        if appointment.status == models.Status.cancelled:
            raise HTTPException(status_code=400, detail="Cannot bill for a cancelled appointment")
            
        # Prevent duplicate billing for the same appointment
        existing_billing = db.query(models.Billing).filter(
            models.Billing.appointment_id == billing.appointment_id,
            models.Billing.is_active == True
        ).first()
        if existing_billing:
            raise HTTPException(status_code=400, detail="Billing already exists for this appointment")
            
    total_amount = billing.consultation_fee + billing.additional_charges
    
    db_billing = models.Billing(
        **billing.model_dump(),
        total_amount=total_amount,
        created_by=current_user.id,
        updated_by=current_user.id
    )
    db.add(db_billing)
    try:
        db.commit()
        db.refresh(db_billing)
        return db_billing
    except exc.IntegrityError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Database integrity error: {str(e.orig)}")

def update_billing(db: Session, billing_id: int, billing_update: schemas.BillingUpdate, current_user: models.User):
    db_billing = get_billing(db, billing_id)
    if not db_billing:
        raise HTTPException(status_code=404, detail="Billing not found")
        
    update_data = billing_update.model_dump(exclude_unset=True)
    
    for key, value in update_data.items():
        setattr(db_billing, key, value)
        
    # Recalculate total amount if additional_charges changed
    if 'additional_charges' in update_data:
        db_billing.total_amount = db_billing.consultation_fee + db_billing.additional_charges
        
    db_billing.updated_by = current_user.id
    try:
        db.commit()
        db.refresh(db_billing)
        return db_billing
    except exc.IntegrityError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Database integrity error: {str(e.orig)}")

def delete_billing(db: Session, billing_id: int, current_user: models.User):
    db_billing = get_billing(db, billing_id)
    if not db_billing:
        raise HTTPException(status_code=404, detail="Billing not found")
        
    db_billing.is_active = False
    db_billing.updated_by = current_user.id
    try:
        db.commit()
        db.refresh(db_billing)
        return db_billing
    except exc.IntegrityError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Database integrity error: {str(e.orig)}")

# ---- Reporting Services ----

from sqlalchemy import func

def get_revenue_report(db: Session, doctor_id: Optional[int] = None, report_from: Optional[str] = None, report_to: Optional[str] = None):
    query = db.query(func.sum(models.Billing.total_amount)).filter(
        models.Billing.is_active == True,
        models.Billing.payment_status == models.PaymentStatus.paid
    )
    
    if doctor_id:
        query = query.filter(models.Billing.doctor_id == doctor_id)
        
    if report_from:
        try:
            from_date = datetime.fromisoformat(report_from)
            query = query.filter(models.Billing.created_at >= from_date)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid from date format")
            
    if report_to:
        try:
            to_date = datetime.fromisoformat(report_to)
            query = query.filter(models.Billing.created_at <= to_date)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid to date format")
            
    total_revenue = query.scalar() or 0.0
    
    return schemas.RevenueReportResponse(
        doctor_id=doctor_id,
        total_revenue=total_revenue,
        report_from=report_from,
        report_to=report_to
    )
