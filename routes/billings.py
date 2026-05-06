from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from typing import List, Optional
import schemas, services, models, auth, database

router = APIRouter(prefix="/billings", tags=["Billings"])

def require_admin(current_user: models.User = Depends(auth.get_current_user)):
    if current_user.role != models.Role.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return current_user

@router.get("", response_model=schemas.PaginatedResponse[schemas.BillingResponse])
def read_billings(
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    payment_status: Optional[models.PaymentStatus] = None,
    doctor_id: Optional[int] = None,
    patient_id: Optional[int] = None,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    if current_user.role == models.Role.doctor:
        if not current_user.doctor_profile:
             return {"total_records": 0, "current_page": 1, "limit_per_page": limit, "data": []}
        if doctor_id and doctor_id != current_user.doctor_profile.id:
            raise HTTPException(status_code=403, detail="Cannot access billings for another doctor")
        doctor_id = current_user.doctor_profile.id

    billings, total = services.get_billings(db, skip=skip, limit=limit, payment_status=payment_status, doctor_id=doctor_id, patient_id=patient_id)
    return {
        "total_records": total,
        "current_page": (skip // limit) + 1,
        "limit_per_page": limit,
        "data": billings
    }

@router.post("", response_model=schemas.BillingResponse, status_code=status.HTTP_201_CREATED)
def create_billing(billing: schemas.BillingCreate, db: Session = Depends(database.get_db), current_user: models.User = Depends(auth.get_current_user)):
    if current_user.role == models.Role.doctor and current_user.doctor_profile:
        if billing.doctor_id != current_user.doctor_profile.id:
             raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Doctors can only create bills for themselves")
    return services.create_billing(db, billing, current_user)

@router.get("/{billing_id}", response_model=schemas.BillingResponse)
def get_billing(billing_id: int, db: Session = Depends(database.get_db), current_user: models.User = Depends(auth.get_current_user)):
    billing = services.get_billing(db, billing_id)
    if not billing:
        raise HTTPException(status_code=404, detail="Billing not found")
        
    if current_user.role == models.Role.doctor and current_user.doctor_profile:
        if billing.doctor_id != current_user.doctor_profile.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access forbidden")
            
    return billing

@router.put("/{billing_id}", response_model=schemas.BillingResponse)
def update_billing_put(billing_id: int, billing_update: schemas.BillingUpdate, db: Session = Depends(database.get_db), current_user: models.User = Depends(auth.get_current_user)):
    billing = services.get_billing(db, billing_id)
    if not billing:
        raise HTTPException(status_code=404, detail="Billing not found")
        
    if current_user.role == models.Role.doctor and current_user.doctor_profile:
        if billing.doctor_id != current_user.doctor_profile.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access forbidden")
            
    return services.update_billing(db, billing_id, billing_update, current_user)

@router.patch("/{billing_id}", response_model=schemas.BillingResponse)
def patch_billing(billing_id: int, billing_update: schemas.BillingUpdate, db: Session = Depends(database.get_db), current_user: models.User = Depends(auth.get_current_user)):
    return update_billing_put(billing_id, billing_update, db, current_user)

@router.delete("/{billing_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_billing(billing_id: int, db: Session = Depends(database.get_db), current_user: models.User = Depends(require_admin)):
    services.delete_billing(db, billing_id, current_user)
