from sqlalchemy.orm import Session
from ..controllers.auth_controller import AuthController
from ..schemas.schemas import UserCreate

class AuthService:
    @staticmethod
    def login_user(db: Session, username_or_email: str, password_plain: str):
        return AuthController.login(db, username_or_email, password_plain)

    @staticmethod
    def register_user(db: Session, user_in: UserCreate):
        return AuthController.register(db, user_in)
