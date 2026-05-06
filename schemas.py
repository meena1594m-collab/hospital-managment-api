from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import List, Optional, Generic, TypeVar
from datetime import datetime
from models import Role, Status, PaymentStatus, PaymentMode

T = TypeVar("T")

class PaginatedResponse(BaseModel, Generic[T]):
    total_records: int
    current_page: int
    limit_per_page: int
    data: List[T]

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None
    role: Optional[Role] = None

# ---- User Schemas ----

class UserBase(BaseModel):
    email: EmailStr

class UserCreate(UserBase):
    password: str = Field(..., min_length=6)
    role: Role = Role.doctor

class UserResponse(UserBase):
    id: int
    role: Role
    is_active: bool

    model_config = ConfigDict(from_attributes=True)

# ---- Patient Schemas ----

class PatientBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    age: int = Field(..., gt=0, le=120)
    doctor_id: int

class PatientCreate(PatientBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "John Doe",
                "age": 30,
                "doctor_id": 1
            }
        }
    )

class PatientUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    age: Optional[int] = Field(None, gt=0, le=120)
    doctor_id: Optional[int] = None

class PatientResponse(PatientBase):
    id: int
    is_active: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

# ---- Doctor Schemas ----

class DoctorBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    phone: str = Field(..., pattern=r"^\d{10}$", description="Must be exactly 10 digits")
    specialization: str

class DoctorCreate(DoctorBase):
    email: EmailStr
    password: str = Field(..., min_length=6)

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "name": "Dr. Smith",
                "phone": "1234567890",
                "specialization": "Cardiology",
                "email": "smith@example.com",
                "password": "strongpassword"
            }
        }
    )

class DoctorUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    phone: Optional[str] = Field(None, pattern=r"^\d{10}$")
    specialization: Optional[str] = None

class DoctorResponse(DoctorBase):
    id: int
    is_active: bool
    user_id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

# ---- Appointment Schemas ----

class AppointmentBase(BaseModel):
    doctor_id: int
    patient_id: int
    appointment_date: datetime
    status: Status = Status.scheduled

class AppointmentCreate(AppointmentBase):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "doctor_id": 1,
                "patient_id": 1,
                "appointment_date": "2026-05-10T10:00:00Z",
                "status": "scheduled"
            }
        }
    )

class AppointmentUpdate(BaseModel):
    doctor_id: Optional[int] = None
    patient_id: Optional[int] = None
    appointment_date: Optional[datetime] = None
    status: Optional[Status] = None

class AppointmentResponse(AppointmentBase):
    id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

# ---- Billing Schemas ----

class BillingBase(BaseModel):
    patient_id: int
    doctor_id: int
    appointment_id: Optional[int] = None
    consultation_fee: float = Field(0.0, ge=0.0)
    additional_charges: float = Field(0.0, ge=0.0)
    payment_status: PaymentStatus = PaymentStatus.pending
    payment_mode: Optional[PaymentMode] = None

class BillingCreate(BillingBase):
    pass

class BillingUpdate(BaseModel):
    payment_status: Optional[PaymentStatus] = None
    payment_mode: Optional[PaymentMode] = None
    additional_charges: Optional[float] = Field(None, ge=0.0)

class BillingResponse(BillingBase):
    id: int
    total_amount: float
    is_active: bool
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

# ---- Report Schemas ----

class RevenueReportResponse(BaseModel):
    doctor_id: Optional[int] = None
    total_revenue: float
    report_from: Optional[str] = None
    report_to: Optional[str] = None
