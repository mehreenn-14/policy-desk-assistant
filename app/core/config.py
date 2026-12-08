"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Centralized application settings.

    Secrets such as ``gemini_api_key`` are stored as ``SecretStr`` so they are
    not accidentally exposed in logs, reprs, or serialized output.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = Field(default="Policy Desk Assistant")
    institution_name: str = Field(default="Northfield Institute")
    app_version: str = Field(default="0.1.0")
    app_env: str = Field(default="development")

    gemini_api_key: SecretStr | None = Field(default=None)
    gemini_model_id: str = Field(default="gemini-3.8-flash")

    backend_host: str = Field(default="127.0.0.1")
    backend_port: int = Field(default=8000, ge=1, le=65535)
    backend_url: str = Field(default="http://127.0.0.1:8000")
    backend_request_timeout_seconds: float = Field(default=180.0, ge=5.0, le=600.0)
    streamlit_port: int = Field(default=8501, ge=1, le=65535)

    context_token_budget: int = Field(default=4000, ge=256)
    public_knowledge_base_dir: str = Field(default="knowledge_base/public")

    def resolved_public_kb_dir(self) -> Path:
        """Return the absolute path to the configured public knowledge-base directory."""
        candidate = Path(self.public_knowledge_base_dir)
        if candidate.is_absolute():
            return candidate
        return (PROJECT_ROOT / candidate).resolve()

    def has_gemini_api_key(self) -> bool:
        """Return True if a non-placeholder Gemini API key is configured."""
        if self.gemini_api_key is None:
            return False
        raw = self.gemini_api_key.get_secret_value().strip()
        return bool(raw) and raw != "your-gemini-api-key-here"

    def public_summary(self) -> dict[str, Any]:
        """Return non-sensitive configuration metadata safe for diagnostics."""
        return {
            "app_name": self.app_name,
            "institution_name": self.institution_name,
            "app_version": self.app_version,
            "app_env": self.app_env,
            "gemini_model_id": self.gemini_model_id,
            "gemini_api_key_configured": self.has_gemini_api_key(),
            "backend_url": self.backend_url,
            "context_token_budget": self.context_token_budget,
        }


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
