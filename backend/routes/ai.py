from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import List, Dict, Any
import datetime

from ..database import get_db
from ..schemas.schemas import RedistributionSuggestionResponse
from ..services.ai_service import AIService
from ..services.decision_service import DecisionService
from ..auth.dependencies import get_current_user
from ..models import User, Batch, Telemetry

router = APIRouter(prefix="/ai", tags=["Predictive Analytics / Redistribution"])

class UpdateSuggestionStatusRequest(BaseModel):
    status: str  # Accepted, Rejected, etc.

@router.get("/predict/{batch_id}", response_model=Dict[str, Any])
def get_ai_prediction(
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Get live AI predictive dashboard analytics for a batch.
    Includes Spoilage Probability, Expiry Risk, Confidence Score, Trends, and Final Decision.
    """
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Batch not found"
        )

    # Fetch telemetries to build temperature & humidity trends and find latest reading
    telemetries = db.query(Telemetry).filter(Telemetry.batch_id == batch_id).order_by(Telemetry.timestamp.asc()).all()

    # Latest reading values or medicine defaults if no telemetries exist
    if telemetries:
        latest_temp = telemetries[-1].temperature
        latest_hum = telemetries[-1].humidity
    else:
        # Defaults based on medicine safe thresholds or standard defaults
        med = batch.medicine
        if med:
            latest_temp = (med.min_temp + med.max_temp) / 2.0
            latest_hum = (med.min_humidity + med.max_humidity) / 2.0
        else:
            latest_temp = 5.0
            latest_hum = 45.0

    storage_duration_days = float(max(0, (datetime.datetime.utcnow() - batch.manufacture_date).days))

    # Run scikit-learn model / fallback heuristic prediction
    from ..ai.predictor import predict_batch_status
    prediction = predict_batch_status(
        temperature=latest_temp,
        humidity=latest_hum,
        manufacturing_date=batch.manufacture_date,
        expiry_date=batch.expiry_date,
        storage_duration_days=storage_duration_days
    )

    # Run Decision Engine
    decision_result = DecisionService.run_decision_engine(db, batch_id)
    decision = decision_result.get("decision", {})

    # Build trends
    temp_trend = [{"timestamp": t.timestamp.isoformat() if t.timestamp else None, "value": t.temperature} for t in telemetries]
    hum_trend = [{"timestamp": t.timestamp.isoformat() if t.timestamp else None, "value": t.humidity} for t in telemetries]

    return {
        "batch_id": batch.id,
        "batch_number": batch.batch_number,
        "spoilage_probability": prediction.get("spoilage_probability", 0.0),
        "expiry_risk": prediction.get("expiry_risk", "Low"),
        "confidence_score": prediction.get("confidence_score", 0.90),
        "status": decision.get("status", "Safe"),
        "temperature_trend": temp_trend,
        "humidity_trend": hum_trend,
        "latest_temperature": latest_temp,
        "latest_humidity": latest_hum,
        "final_decision": decision.get("status", "Safe"),
        "recommendation_message": decision.get("recommendation_message", ""),
        "decision_priority": decision.get("priority", "Low"),
        "blockchain_tx_hash": decision_result.get("blockchain_tx_hash")
    }

@router.post("/suggestions/{batch_id}", response_model=List[RedistributionSuggestionResponse])
def run_redistribution_forecasting(
    batch_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Run Scikit-Learn/AI predictive redistribution forecasting for a specific batch. Requires authentication.
    """
    return AIService.run_redistribution_forecasting(db, batch_id)

@router.get("/suggestions", response_model=List[RedistributionSuggestionResponse])
def get_user_suggestions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve pending redistribution suggestions involving the current user. Requires authentication.
    """
    return AIService.get_user_redistribution_tasks(db, current_user)

@router.put("/suggestions/{suggestion_id}", response_model=RedistributionSuggestionResponse)
def update_suggestion_status(
    suggestion_id: str,
    req_body: UpdateSuggestionStatusRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Accept or Reject a redistribution suggestion. Requires authentication.
    """
    return AIService.process_ai_suggestion(db, suggestion_id, req_body.status)


@router.post("/suggestions/{suggestion_id}/execute")
def execute_redistribution(
    suggestion_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Execute an Accepted redistribution suggestion (current stock owner confirms).

    Only the current stock owner (suggestion.source_owner_id) may execute.
    Creates a child batch lot, reduces source quantity, writes audit + blockchain
    records, and marks the suggestion Completed — all atomically.

    Requires authentication.
    """
    from ..services.ai_service import AIService
    return AIService.execute_redistribution(db, suggestion_id, current_user)
