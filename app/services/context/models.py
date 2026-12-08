"""Pydantic models for context assembly and budget tracking."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.services.retrieval.models import RetrievedPassage


class ConversationMessage(BaseModel):
    """A single turn in the active session conversation history."""

    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1)

    @field_validator("content")
    @classmethod
    def strip_content(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Conversation message content must not be blank.")
        return cleaned


class ContextBudgetStats(BaseModel):
    """Deterministic accounting of token budget usage and trimming decisions."""

    token_budget: int = Field(..., ge=1)
    system_tokens: int = Field(..., ge=0)
    question_tokens: int = Field(..., ge=0)
    retrieved_tokens: int = Field(..., ge=0)
    history_tokens: int = Field(..., ge=0)
    total_tokens: int = Field(..., ge=0)
    dropped_history_messages: int = Field(default=0, ge=0)
    dropped_passages: int = Field(default=0, ge=0)
    excluded_restricted_passages: int = Field(default=0, ge=0)
    sanitized_history_messages: int = Field(default=0, ge=0)
    passages_with_untrusted_directives: int = Field(default=0, ge=0)


class AssembledContext(BaseModel):
    """Separated trusted instructions and untrusted user/policy payload for the LLM."""

    system_instruction: str
    user_payload: str
    included_passages: list[RetrievedPassage] = Field(default_factory=list)
    included_history: list[ConversationMessage] = Field(default_factory=list)
    budget_stats: ContextBudgetStats
