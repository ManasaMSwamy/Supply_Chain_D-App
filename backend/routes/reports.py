from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Dict, Any
import datetime
from sqlalchemy import func

from ..database import get_db
from ..schemas.schemas import AuditLogResponse
from ..services.report_service import ReportService
from ..auth.dependencies import get_current_user
from ..models import User, Batch, Telemetry, Alert, Medicine

router = APIRouter(prefix="/reports", tags=["Reports & Analytics"])

@router.get("/summary", response_model=Dict[str, Any])
def get_dashboard_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get the overall dashboard summary metrics. Requires authentication.
    """
    return ReportService.generate_dashboard_metrics(db)

@router.get("/audit", response_model=List[AuditLogResponse])
def get_audit_trail(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get system audit log trails. Requires authentication.
    """
    return ReportService.get_system_audit_trail(db, skip=skip, limit=limit)

@router.get("/daily", response_model=List[Dict[str, Any]])
def get_daily_report(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve Daily Reports aggregated by day for the last 14 days.
    """
    results = []
    today = datetime.date.today()
    for i in range(14):
        day = today - datetime.timedelta(days=i)
        day_start = datetime.datetime.combine(day, datetime.time.min)
        day_end = datetime.datetime.combine(day, datetime.time.max)
        
        batches_created = db.query(Batch).filter(Batch.created_at >= day_start, Batch.created_at <= day_end).count()
        telemetries_logged = db.query(Telemetry).filter(Telemetry.timestamp >= day_start, Telemetry.timestamp <= day_end).count()
        alerts_triggered = db.query(Alert).filter(Alert.timestamp >= day_start, Alert.timestamp <= day_end).count()
        alerts_resolved = db.query(Alert).filter(Alert.timestamp >= day_start, Alert.timestamp <= day_end, Alert.status == "Resolved").count()
        
        results.append({
            "date": day.isoformat(),
            "batches_created": batches_created,
            "telemetries_logged": telemetries_logged,
            "alerts_triggered": alerts_triggered,
            "alerts_resolved": alerts_resolved
        })
    return results

@router.get("/weekly", response_model=List[Dict[str, Any]])
def get_weekly_report(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve Weekly Reports aggregated by week for the last 8 weeks.
    """
    results = []
    today = datetime.date.today()
    for i in range(8):
        # Week range
        start_of_week = today - datetime.timedelta(days=today.weekday() + (i * 7))
        end_of_week = start_of_week + datetime.timedelta(days=6)
        
        week_start_dt = datetime.datetime.combine(start_of_week, datetime.time.min)
        week_end_dt = datetime.datetime.combine(end_of_week, datetime.time.max)
        
        batches_created = db.query(Batch).filter(Batch.created_at >= week_start_dt, Batch.created_at <= week_end_dt).count()
        telemetries_logged = db.query(Telemetry).filter(Telemetry.timestamp >= week_start_dt, Telemetry.timestamp <= week_end_dt).count()
        alerts_triggered = db.query(Alert).filter(Alert.timestamp >= week_start_dt, Alert.timestamp <= week_end_dt).count()
        alerts_resolved = db.query(Alert).filter(Alert.timestamp >= week_start_dt, Alert.timestamp <= week_end_dt, Alert.status == "Resolved").count()
        
        results.append({
            "week_range": f"{start_of_week.isoformat()} to {end_of_week.isoformat()}",
            "batches_created": batches_created,
            "telemetries_logged": telemetries_logged,
            "alerts_triggered": alerts_triggered,
            "alerts_resolved": alerts_resolved
        })
    return results

@router.get("/monthly", response_model=List[Dict[str, Any]])
def get_monthly_report(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve Monthly Reports aggregated by month for the last 6 months.
    """
    results = []
    today = datetime.date.today()
    for i in range(6):
        # Let's target this month and previous months
        year = today.year
        month = today.month - i
        while month <= 0:
            month += 12
            year -= 1
            
        start_of_month = datetime.date(year, month, 1)
        if month == 12:
            end_of_month = datetime.date(year + 1, 1, 1) - datetime.timedelta(days=1)
        else:
            end_of_month = datetime.date(year, month + 1, 1) - datetime.timedelta(days=1)
            
        month_start_dt = datetime.datetime.combine(start_of_month, datetime.time.min)
        month_end_dt = datetime.datetime.combine(end_of_month, datetime.time.max)
        
        batches_created = db.query(Batch).filter(Batch.created_at >= month_start_dt, Batch.created_at <= month_end_dt).count()
        telemetries_logged = db.query(Telemetry).filter(Telemetry.timestamp >= month_start_dt, Telemetry.timestamp <= month_end_dt).count()
        alerts_triggered = db.query(Alert).filter(Alert.timestamp >= month_start_dt, Alert.timestamp <= month_end_dt).count()
        alerts_resolved = db.query(Alert).filter(Alert.timestamp >= month_start_dt, Alert.timestamp <= month_end_dt, Alert.status == "Resolved").count()
        
        results.append({
            "month_name": start_of_month.strftime("%B %Y"),
            "batches_created": batches_created,
            "telemetries_logged": telemetries_logged,
            "alerts_triggered": alerts_triggered,
            "alerts_resolved": alerts_resolved
        })
    return results

@router.get("/shipments", response_model=List[Dict[str, Any]])
def get_shipment_report(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve detailed Shipment Reports containing current custody details and verification statuses.
    """
    batches = db.query(Batch).all()
    results = []
    for b in batches:
        results.append({
            "batch_id": b.id,
            "batch_number": b.batch_number,
            "medicine_name": b.medicine.name if b.medicine else "Unknown Medicine",
            "medicine_code": b.medicine.code if b.medicine else "N/A",
            "manufacturer_username": b.manufacturer.username if b.manufacturer else "System",
            "current_owner_username": b.current_owner.username if b.current_owner else "System",
            "quantity": b.quantity,
            "status": b.status,
            "created_at": b.created_at.isoformat() if b.created_at else None,
            "manufacture_date": b.manufacture_date.isoformat() if b.manufacture_date else None,
            "expiry_date": b.expiry_date.isoformat() if b.expiry_date else None,
            "blockchain_contract": b.smart_contract_address or "Not Pinned",
            "ipfs_hash": b.ipfs_hash or "No Manifest",
            "ai_decision_status": b.ai_decision_status or "Not Analyzed",
            "ai_decision_priority": b.ai_decision_priority or "Low",
            "ai_recommendation_msg": b.ai_recommendation_msg or "No recommendation generated yet."
        })
    return results

@router.get("/medicines", response_model=List[Dict[str, Any]])
def get_medicine_report(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve Medicine Inventory, standard safeties and tracking metrics.
    """
    medicines = db.query(Medicine).all()
    results = []
    for m in medicines:
        batches = db.query(Batch).filter(Batch.medicine_id == m.id).all()
        total_batches = len(batches)
        total_quantity = sum(b.quantity for b in batches)
        
        results.append({
            "medicine_id": m.id,
            "name": m.name,
            "code": m.code,
            "description": m.description or "",
            "min_temp": m.min_temp,
            "max_temp": m.max_temp,
            "min_humidity": m.min_humidity,
            "max_humidity": m.max_humidity,
            "total_batches_count": total_batches,
            "total_stock_quantity": total_quantity,
            "generic_name": m.generic_name or "",
            "brand_name": m.brand_name or "",
            "manufacturer_name": m.manufacturer_name or "",
            "license_number": m.license_number or "",
            "dosage_form": m.dosage_form or "",
            "strength": m.strength or "",
            "shelf_life": m.shelf_life or "",
            "image_data": m.image_data or ""
        })
    return results


