"""Health-check endpoint for the Policy Desk Assistant backend."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import get_settings

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Structured health-check payload."""

    status: Literal["ok"]
    service: str
    institution: str
    environment: str
    version: str
    gemini_model: str


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Return basic service availability and non-sensitive runtime metadata."""
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service=f"{settings.app_name} API",
        institution=settings.institution_name,
        environment=settings.app_env,
        version=settings.app_version,
        gemini_model=settings.gemini_model_id,
    )
