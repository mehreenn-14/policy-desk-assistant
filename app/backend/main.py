"""FastAPI application entry point for Policy Desk Assistant."""

from fastapi import FastAPI

from app.backend.api.chat import router as chat_router
from app.backend.api.health import router as health_router
from app.backend.api.retrieval import router as retrieval_router
from app.core.config import get_settings


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()
    application = FastAPI(
        title=f"{settings.app_name} API",
        description=(
            "Backend API for the Northfield Institute Policy Desk Assistant "
            "(academic capstone demonstration)."
        ),
        version=settings.app_version,
    )
    application.include_router(health_router)
    application.include_router(retrieval_router)
    application.include_router(chat_router)
    return application


app = create_app()
