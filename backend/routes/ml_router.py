from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from ..ml.spoilage_predictor import predict, load_model, MODEL_VERSION

router = APIRouter()

class PredictIn(BaseModel):
    medicine_type: str
    temperature: float
    humidity: float
    min_temp: float
    max_temp: float
    min_humidity: float
    max_humidity: float
    temp_deviation: Optional[float] = 0.0
    humidity_deviation: Optional[float] = 0.0
    duration_outside: Optional[float] = 0.0

@router.get("/ml/model-info")
def model_info():
    try:
        load_model()
        return {"model_version": MODEL_VERSION, "status": "loaded", "experimental": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/ml/predict")
def predict_risk(payload: PredictIn):
    try:
        return predict(payload.dict())
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

from fastapi import Depends
from sqlalchemy.orm import Session
from ..database.database import get_db
from ..services.batch_spoilage_prediction import predict_batch

class BatchPredictIn(BaseModel):
    batch_id: str

@router.post("/ml/predict-batch")
def predict_batch_endpoint(payload: BatchPredictIn, db: Session = Depends(get_db)):
    return predict_batch(db, payload.batch_id)
