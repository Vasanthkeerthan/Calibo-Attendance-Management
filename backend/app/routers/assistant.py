"""Calibo Intelligent Assistant API endpoints."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import User
from app.services.assistant import ROLE_SUGGESTIONS, ask_assistant

router = APIRouter(prefix="/api/assistant", tags=["Calibo Assistant"])


class AssistantQuestion(BaseModel):
    question: str = Field(..., min_length=1, max_length=400)


@router.get("/suggestions")
def get_suggestions(current_user: User = Depends(get_current_user)):
    return {
        "role": current_user.role,
        "suggestions": ROLE_SUGGESTIONS.get(current_user.role, []),
    }


@router.post("/ask")
def ask_endpoint(
    payload: AssistantQuestion,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ask_assistant(db, current_user, payload.question)
