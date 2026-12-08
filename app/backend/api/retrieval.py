"""FastAPI retrieval endpoint for searching public institutional policies."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field, field_validator

from app.core.config import get_settings
from app.services.retrieval import (
    PolicyRetrievalEngine,
    PublicKnowledgeBaseError,
    RetrievalResponse,
)

router = APIRouter(prefix="/api/retrieval", tags=["retrieval"])


class RetrievalSearchRequest(BaseModel):
    """Validated request payload for keyword-based policy search."""

    query: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="Student question or policy search query.",
    )
    top_k: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Maximum number of relevant policy sections to return.",
    )
    reference_date: date | None = Field(
        default=None,
        description=(
            "Optional ISO date (YYYY-MM-DD) used to evaluate policy effective dates. "
            "Defaults to the current date when omitted."
        ),
    )

    @field_validator("query")
    @classmethod
    def validate_non_blank_query(cls, value: str) -> str:
        """Reject whitespace-only queries."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Query must not be empty or whitespace only.")
        return cleaned


@router.post("/search", response_model=RetrievalResponse)
def search_policies(payload: RetrievalSearchRequest) -> RetrievalResponse:
    """Search public policy documents and return ranked, cited sections."""
    settings = get_settings()
    public_dir = settings.resolved_public_kb_dir()

    try:
        engine = PolicyRetrievalEngine.from_public_directory(public_dir)
    except PublicKnowledgeBaseError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Public policy knowledge base unavailable: {exc}",
        ) from exc

    return engine.search(
        query=payload.query,
        top_k=payload.top_k,
        reference_date=payload.reference_date,
    )
