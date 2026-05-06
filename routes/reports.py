from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.orm import Session
from typing import Optional
import schemas, services, models, auth, database

router = APIRouter(prefix="/reports", tags=["Reports"])

@router.get("/revenue", response_model=schemas.RevenueReportResponse)
def get_revenue_report(
    doctor_id: Optional[int] = Query(None, description="Filter by Doctor ID"),
    from_date: Optional[str] = Query(None, alias="from", description="Start date in ISO format (e.g. 2024-01-01)"),
    to_date: Optional[str] = Query(None, alias="to", description="End date in ISO format"),
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    if current_user.role == models.Role.doctor:
        if not current_user.doctor_profile:
            return schemas.RevenueReportResponse(doctor_id=doctor_id, total_revenue=0.0, report_from=from_date, report_to=to_date)
        if doctor_id and doctor_id != current_user.doctor_profile.id:
            raise HTTPException(status_code=403, detail="Cannot view reports for another doctor")
        doctor_id = current_user.doctor_profile.id
        
    return services.get_revenue_report(db, doctor_id=doctor_id, report_from=from_date, report_to=to_date)
