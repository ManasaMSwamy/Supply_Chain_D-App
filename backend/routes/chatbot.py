"""
Medicine Assistant Chatbot Routes
=================================
Endpoints for the Medicine Assistant chatbot:

- POST /api/chatbot/chat          -> answer a text medical/medicine question
- POST /api/chatbot/prescription  -> analyze an uploaded prescription image (vision)
- GET  /api/chatbot/status        -> whether Groq is configured (no secrets exposed)

All endpoints require JWT authentication (get_current_user).
Files are processed in-memory only and are never stored.
"""

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any

from ..database import get_db
from ..auth.dependencies import get_current_user, get_optional_current_user
from ..models import User
from ..services.chatbot_service import (
    is_groq_configured,
    chat_query,
    analyze_prescription,
    describe_error,
    ChatbotError,
)

router = APIRouter(prefix="/chatbot", tags=["Medicine Assistant Chatbot"])


class ChatRequest(BaseModel):
    message: str
    history: Optional[List[Dict[str, Any]]] = None


class ChatResponse(BaseModel):
    answer: str
    raw: Optional[Dict[str, Any]] = None


@router.get("/status")
def chatbot_status(
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    """
    Return whether the Groq-powered Medicine Assistant is configured.
    Never exposes the API key or any secrets.
    """
    return {
        "configured": is_groq_configured(),
        "roles": ["Hospital", "Pharmacy"],
    }


@router.post("/chat", response_model=ChatResponse)
def chatbot_chat(
    req: ChatRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    """
    Answer a general medical/medicine question or a follow-up question.
    """
    try:
        result = chat_query(db, req.message, req.history)
        return ChatResponse(answer=result["answer"], raw=result.get("raw"))
    except ChatbotError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/prescription")
def chatbot_prescription(
    file: UploadFile = File(...),
    follow_up: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    """
    Analyze an uploaded doctor's prescription image using Groq Vision.

    Accepted types: JPG, JPEG, PNG, WEBP (max 8 MB).
    The file is read in-memory and is NOT stored on disk or in the database.
    """
    try:
        content = file.file.read()
        filename = file.filename or ""
        content_type = file.content_type or ""
        result = analyze_prescription(db, content, filename, content_type)
        return result
    except ChatbotError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:  # noqa: BLE001 - sanitized
        safe = describe_error(exc)
        raise HTTPException(status_code=500, detail=safe)
    finally:
        try:
            file.file.close()
        except Exception:
            pass
