"""Thin FastAPI chat endpoint delegating policy Q&A to PolicyAssistantService."""

from __future__ import annotations

from datetime import date
import logging

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator

from app.core.config import get_settings
from app.services.assistant import PolicyAssistantService
from app.services.context import ConversationMessage
from app.services.response_validation import PolicyAssistantResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatRequest(BaseModel):
    """Validated request payload for student policy questions."""

    question: str = Field(
        ...,
        min_length=1,
        max_length=10000,
        description="Current student question about Northfield Institute policies.",
    )
    history: list[ConversationMessage] = Field(
        default_factory=list,
        description="Session-only recent conversation messages (oldest to newest).",
    )
    reference_date: date | None = Field(
        default=None,
        description="Optional ISO date (YYYY-MM-DD) for evaluating policy effective dates.",
    )

    @field_validator("question")
    @classmethod
    def validate_non_blank_question(cls, value: str) -> str:
        """Reject whitespace-only questions."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question must not be empty or whitespace only.")
        return cleaned


def get_assistant_service() -> PolicyAssistantService:
    """FastAPI dependency providing the configured PolicyAssistantService."""
    return PolicyAssistantService(settings=get_settings())


@router.post("/ask", response_model=PolicyAssistantResponse)
def ask_policy_question(
    payload: ChatRequest,
    assistant: PolicyAssistantService = Depends(get_assistant_service),
) -> PolicyAssistantResponse:
    """Answer a student policy question using retrieval, context engineering, and Gemini."""
    logger.info("POST /api/chat/ask received (history_turns=%d)", len(payload.history))
    return assistant.answer_question(
        question=payload.question,
        history=payload.history,
        reference_date=payload.reference_date,
    )
