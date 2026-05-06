from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, DateTime, Enum, Float
from sqlalchemy.orm import relationship
from database import Base
from datetime import datetime, timezone
import enum

class Role(str, enum.Enum):
    admin = "admin"
    doctor = "doctor"

class Status(str, enum.Enum):
    scheduled = "scheduled"
    completed = "completed"
    cancelled = "cancelled"

class PaymentStatus(str, enum.Enum):
    pending = "pending"
    paid = "paid"
    cancelled = "cancelled"

class PaymentMode(str, enum.Enum):
    cash = "cash"
    card = "card"
    upi = "upi"

class AuditMixin:
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)

class User(Base, AuditMixin):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    role = Column(Enum(Role), default=Role.doctor, nullable=False)
    is_active = Column(Boolean, default=True)

    doctor_profile = relationship("Doctor", back_populates="user", uselist=False, foreign_keys="[Doctor.user_id]")

class Doctor(Base, AuditMixin):
    __tablename__ = "doctors"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True, nullable=False)
    phone = Column(String, nullable=False)
    specialization = Column(String, index=True, nullable=False)
    is_active = Column(Boolean, default=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)

    user = relationship("User", back_populates="doctor_profile", foreign_keys=[user_id])
    patients = relationship("Patient", back_populates="doctor", foreign_keys="Patient.doctor_id")
    appointments = relationship("Appointment", back_populates="doctor", foreign_keys="Appointment.doctor_id")
    billings = relationship("Billing", back_populates="doctor", foreign_keys="Billing.doctor_id")

class Patient(Base, AuditMixin):
    __tablename__ = "patients"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True, nullable=False)
    age = Column(Integer, nullable=False)
    doctor_id = Column(Integer, ForeignKey("doctors.id"), nullable=False)
    is_active = Column(Boolean, default=True)

    doctor = relationship("Doctor", back_populates="patients", foreign_keys=[doctor_id])
    appointments = relationship("Appointment", back_populates="patient", foreign_keys="Appointment.patient_id")
    billings = relationship("Billing", back_populates="patient", foreign_keys="Billing.patient_id")

class Appointment(Base, AuditMixin):
    __tablename__ = "appointments"

    id = Column(Integer, primary_key=True, index=True)
    doctor_id = Column(Integer, ForeignKey("doctors.id"), nullable=False)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False)
    appointment_date = Column(DateTime, nullable=False, index=True)
    status = Column(Enum(Status), default=Status.scheduled, nullable=False)

    doctor = relationship("Doctor", back_populates="appointments", foreign_keys=[doctor_id])
    patient = relationship("Patient", back_populates="appointments", foreign_keys=[patient_id])
    billing = relationship("Billing", back_populates="appointment", uselist=False, foreign_keys="Billing.appointment_id")

class Billing(Base, AuditMixin):
    __tablename__ = "billings"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, ForeignKey("patients.id"), nullable=False)
    doctor_id = Column(Integer, ForeignKey("doctors.id"), nullable=False)
    appointment_id = Column(Integer, ForeignKey("appointments.id"), nullable=True)
    
    consultation_fee = Column(Float, default=0.0)
    additional_charges = Column(Float, default=0.0)
    total_amount = Column(Float, default=0.0)
    
    payment_status = Column(Enum(PaymentStatus), default=PaymentStatus.pending, nullable=False)
    payment_mode = Column(Enum(PaymentMode), nullable=True)
    is_active = Column(Boolean, default=True)

    patient = relationship("Patient", back_populates="billings", foreign_keys=[patient_id])
    doctor = relationship("Doctor", back_populates="billings", foreign_keys=[doctor_id])
    appointment = relationship("Appointment", back_populates="billing", foreign_keys=[appointment_id])
