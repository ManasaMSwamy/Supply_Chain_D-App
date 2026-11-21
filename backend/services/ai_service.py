from sqlalchemy.orm import Session
from ..controllers.ai_controller import AIController

class AIService:
    @staticmethod
    def run_redistribution_forecasting(db: Session, batch_id: int):
        return AIController.generate_redistribution_suggestions(db, batch_id)

    @staticmethod
    def get_user_redistribution_tasks(db: Session, current_user):
        return AIController.get_pending_suggestions(db, current_user)

    @staticmethod
    def process_ai_suggestion(db: Session, suggestion_id: int, status: str):
        return AIController.update_suggestion_status(db, suggestion_id, status)

    @staticmethod
    def execute_redistribution(db: Session, suggestion_id: str, current_user):
        return AIController.execute_redistribution(db, suggestion_id, current_user)
