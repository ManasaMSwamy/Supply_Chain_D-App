import uuid
import hashlib
from sqlalchemy.orm import Session
from ..models.models import Batch, Alert, RedistributionSuggestion, BlockchainTransaction, AuditLog, Telemetry
from ..ai.predictor import predict_batch_status
from ..ai.decision_engine import analyze_prediction
from datetime import datetime
from ..controllers.ai_controller import AIController

class DecisionService:
    @staticmethod
    def evaluate_batch_safety_rules(db: Session, batch_id: str) -> dict:
        """
        Calculates safety and compliance metrics to make rule-based distribution decisions.
        """
        batch = db.query(Batch).filter(Batch.id == batch_id).first()
        if not batch:
            return {"status": "error", "message": "Batch not found"}

        # Rule 1: Expiry risk evaluation
        days_to_expiry = (batch.expiry_date - datetime.utcnow()).days
        high_risk_expiry = days_to_expiry < 60

        # Rule 2: Active warnings check
        active_alerts = db.query(Alert).filter(
            Alert.batch_id == batch_id,
            Alert.status == "Active"
        ).count()

        # Decide current safe routing status
        if active_alerts > 0:
            recommended_action = "FLAGGED_FOR_AUDIT"
            safety_score = max(100 - (active_alerts * 25), 0)
        elif high_risk_expiry:
            recommended_action = "SUGGEST_REDISTRIBUTION"
            safety_score = max(days_to_expiry * 1.5, 10)
        else:
            recommended_action = "MAINTAIN_CURRENT_ROUTE"
            safety_score = 100

        return {
            "batch_number": batch.batch_number,
            "safety_score": float(safety_score),
            "days_to_expiry": days_to_expiry,
            "expiry_risk": "High" if high_risk_expiry else "Low",
            "active_alerts": active_alerts,
            "recommended_action": recommended_action,
            "timestamp": datetime.utcnow().isoformat()
        }

    @staticmethod
    def run_decision_engine(db: Session, batch_id: str) -> dict:
        """
        Runs the Decision Engine for a batch based on latest AI prediction results:
        - Marks batch as Safe or Unsafe (in both batch status and dynamic columns)
        - Recommends redistribution if needed (by creating suggestions)
        - Generates priority (High, Medium, Low)
        - Creates alert notifications if Unsafe
        - Records the decision in database and audit logs
        - Connects with Blockchain ledger transactions
        """
        batch = db.query(Batch).filter(Batch.id == batch_id).first()
        if not batch:
            return {"status": "error", "message": "Batch not found"}

        # Fetch latest telemetry to run predictive analytics
        latest_telemetry = db.query(Telemetry).filter(Telemetry.batch_id == batch_id).order_by(Telemetry.timestamp.desc()).first()
        
        if latest_telemetry:
            latest_temp = latest_telemetry.temperature
            latest_hum = latest_telemetry.humidity
        else:
            med = batch.medicine
            if med:
                latest_temp = (med.min_temp + med.max_temp) / 2.0
                latest_hum = (med.min_humidity + med.max_humidity) / 2.0
            else:
                latest_temp = 5.0
                latest_hum = 45.0

        storage_duration_days = float(max(0, (datetime.utcnow() - batch.manufacture_date).days))

        # 1. Run AI Prediction
        prediction = predict_batch_status(
            temperature=latest_temp,
            humidity=latest_hum,
            manufacturing_date=batch.manufacture_date,
            expiry_date=batch.expiry_date,
            storage_duration_days=storage_duration_days
        )

        # 2. Run Decision Engine Analysis
        decision = analyze_prediction(prediction)

        # 3. Record Decision in Batch Model Columns
        batch.ai_decision_status = decision["status"]
        batch.ai_decision_priority = decision["priority"]
        batch.ai_recommendation_msg = decision["recommendation_message"]
        batch.ai_last_analyzed = datetime.utcnow()

        # 4. Create Alert Notifications if Unsafe or High Priority
        alerts_created = []
        if decision["status"] == "Unsafe" or decision["priority"] == "High":
            # Check if alert already exists for this batch
            existing_alert = db.query(Alert).filter(
                Alert.batch_id == batch_id,
                Alert.type == "AIDecisionAlert",
                Alert.status == "Active"
            ).first()

            if not existing_alert:
                alert = Alert(
                    id=str(uuid.uuid4()),
                    batch_id=batch_id,
                    telemetry_id=latest_telemetry.id if latest_telemetry else None,
                    type="AIDecisionAlert",
                    severity=decision["priority"],
                    message=decision["recommendation_message"],
                    status="Active",
                    timestamp=datetime.utcnow()
                )
                db.add(alert)
                alerts_created.append(alert)

        # 5. Recommend Redistribution if Needed
        suggestions_created = []
        if decision["recommend_redistribution"]:
            # Check if any redistribution suggestion already exists for this batch
            existing_suggestion = db.query(RedistributionSuggestion).filter(
                RedistributionSuggestion.batch_id == batch_id,
                RedistributionSuggestion.status == "Pending"
            ).first()

            if not existing_suggestion:
                # Generate suggestions using the AIController method
                suggestions_created = AIController.generate_redistribution_suggestions(db, batch_id)

        # 6. Record Cryptographic Proof on Blockchain
        tx_hash = "0x" + hashlib.sha256(f"ai_decision_{batch.id}_{datetime.utcnow().isoformat()}".encode("utf-8")).hexdigest()
        blockchain_tx = BlockchainTransaction(
            id=str(uuid.uuid4()),
            batch_id=batch.id,
            tx_hash=tx_hash,
            from_address="0x0000000000000000000000000000000000000000",
            to_address="0x" + hashlib.md5(batch.id.encode("utf-8")).hexdigest() + "00000000",
            action=f"RECORD_AI_DECISION_{decision['status'].upper()}",
            block_number=3000000 + db.query(BlockchainTransaction).count()
        )
        db.add(blockchain_tx)

        # 7. Add System Audit Log
        audit_log = AuditLog(
            id=str(uuid.uuid4()),
            action="RecordAIDecision",
            table_name="batches",
            record_id=batch.id,
            old_value=None,
            new_value=f"Decision: {decision['status']}, Priority: {decision['priority']}, Message: {decision['recommendation_message']}"
        )
        db.add(audit_log)

        db.commit()

        return {
            "status": "success",
            "decision": decision,
            "alerts_created_count": len(alerts_created),
            "suggestions_created_count": len(suggestions_created),
            "blockchain_tx_hash": tx_hash
        }
