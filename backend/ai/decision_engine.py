import datetime
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger("decision_engine")

def analyze_prediction(prediction: Dict[str, Any]) -> Dict[str, Any]:
    """
    Analyze the AI prediction and make decision outcomes.
    Returns:
    - is_safe: bool
    - status: str ("Safe" or "Unsafe")
    - priority: str ("High", "Medium", "Low")
    - recommend_redistribution: bool
    - recommendation_message: str
    """
    spoilage_prob = prediction.get("spoilage_probability", 0.0)
    expiry_risk = prediction.get("expiry_risk", "Low")
    current_status = prediction.get("status", "Safe")
    confidence_score = prediction.get("confidence_score", 1.0)
    
    # 1. Determine Safety Status (Mark Safe or Unsafe)
    # A batch is marked Unsafe if spoilage probability exceeds 45%, or it has high expiry risk, or status is explicitly Unsafe.
    is_safe = True
    if spoilage_prob > 0.45 or expiry_risk == "High" or current_status == "Unsafe":
        is_safe = False
    
    status = "Safe" if is_safe else "Unsafe"

    # 2. Recommend Redistribution
    # Redistribution makes sense when the medicine is currently safe but has a moderate to high expiry risk or 
    # moderate spoilage probability, so it should be consumed/moved to a high-demand node quickly before spoiling.
    # If already unsafe, redistribution is NOT recommended (should be disposed).
    recommend_redistribution = False
    if is_safe:
        if expiry_risk == "Medium" or spoilage_prob > 0.20:
            recommend_redistribution = True

    # 3. Assign Priority (High, Medium, Low)
    # Priority is assigned based on urgency.
    # Unsafe items require High priority action (disposal, quarantining).
    # Safe items recommended for redistribution with high probability of spoilage/near expiry get High/Medium priority.
    # Otherwise Low.
    if not is_safe:
        priority = "High"
    elif recommend_redistribution:
        if expiry_risk == "Medium" and spoilage_prob > 0.30:
            priority = "High"
        else:
            priority = "Medium"
    else:
        priority = "Low"

    # 4. Generate Recommendation Message
    message = ""
    if not is_safe:
        if expiry_risk == "High":
            message = "CRITICAL: The batch is expired or at extreme risk of expiry. Do not distribute. Quarantining and immediate safe disposal are highly recommended."
        else:
            message = f"CRITICAL: High spoilage probability ({spoilage_prob:.1%}) detected. The batch has been marked UNSAFE. Do not distribute."
    elif recommend_redistribution:
        if expiry_risk == "Medium":
            message = f"WARNING: Near-expiry warning (Medium Risk). Storage environment is stable, but redistribution to high-demand healthcare facilities is recommended to ensure consumption before expiry."
        else:
            message = f"ADVISORY: Slightly elevated spoilage probability ({spoilage_prob:.1%}). Consider redistributing to a closer storage node with more active logistics to prevent degradation."
    else:
        message = "STABLE: Batch telemetry parameters are within optimal safety ranges. Keep current storage configuration."

    return {
        "is_safe": is_safe,
        "status": status,
        "priority": priority,
        "recommend_redistribution": recommend_redistribution,
        "recommendation_message": message,
        "analysis_timestamp": datetime.datetime.utcnow().isoformat(),
        "ai_confidence": confidence_score
    }
