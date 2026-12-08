"""Dedicated Google Gemini API service layer using the official google-genai SDK.

All Gemini API calls are encapsulated here so route handlers, retrieval logic,
and the Streamlit frontend remain decoupled from the external model provider.
"""

from __future__ import annotations

from typing import Any, Protocol

from google import genai
from google.genai import errors as genai_errors

from app.core.config import Settings, get_settings
from app.services.llm.exceptions import LLMConfigurationError, LLMProviderError
from app.services.response_validation import get_response_json_schema


class LLMProvider(Protocol):
    """Minimal provider interface allowing Gemini to be swapped or mocked cleanly."""

    @property
    def model_id(self) -> str:
        """Configured model identifier."""

    def generate_structured_response(
        self,
        *,
        system_instruction: str,
        user_payload: str,
        response_schema: dict[str, Any] | None = None,
    ) -> str:
        """Generate a raw JSON string from separated system and user inputs."""


class GeminiService:
    """Google Gemini API client wrapper using the v1 Interactions API."""

    def __init__(
        self,
        settings: Settings | None = None,
        client: Any | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._model_id = (self._settings.gemini_model_id or "").strip()
        self._client = client

    @property
    def model_id(self) -> str:
        """Return the configured Gemini model ID."""
        return self._model_id

    def is_configured(self) -> bool:
        """Return True when a non-placeholder API key and model ID are configured."""
        return self._settings.has_gemini_api_key() and bool(self._model_id)

    def _scrub_secret(self, message: str) -> str:
        """Ensure the configured API key is never exposed in exception messages."""
        if self._settings.gemini_api_key is None:
            return message
        raw_secret = self._settings.gemini_api_key.get_secret_value().strip()
        if raw_secret and raw_secret in message:
            return message.replace(raw_secret, "[REDACTED]")
        return message

    def _get_client(self) -> Any:
        """Return an injected test client or lazily initialize the official SDK client."""
        if not self._model_id:
            raise LLMConfigurationError(
                "GEMINI_MODEL_ID is not configured. Set a valid Gemini model ID in .env."
            )

        if self._client is not None:
            return self._client

        if not self._settings.has_gemini_api_key():
            raise LLMConfigurationError(
                "GEMINI_API_KEY is missing or still set to a placeholder value. "
                "Add your Google Gemini API key to your local .env file."
            )

        assert self._settings.gemini_api_key is not None
        api_key = self._settings.gemini_api_key.get_secret_value().strip()
        self._client = genai.Client(api_key=api_key)
        return self._client

    def generate_structured_response(
        self,
        *,
        system_instruction: str,
        user_payload: str,
        response_schema: dict[str, Any] | None = None,
    ) -> str:
        """Invoke Gemini via the Interactions API and return raw JSON text.

        Uses ``store=False`` so student queries are not persisted server-side,
        keeps ``system_instruction`` separate from ``input``, and requests
        strict JSON structured output via ``response_format``.
        """
        client = self._get_client()
        schema = response_schema or get_response_json_schema()

        try:
            interaction = client.interactions.create(
                model=self._model_id,
                system_instruction=system_instruction,
                input=user_payload,
                store=False,
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": schema,
                },
                generation_config={
                    "temperature": 0.1,
                    "thinking_level": "low",
                },
            )
        except genai_errors.APIError as exc:
            safe_detail = self._scrub_secret(str(exc))
            raise LLMProviderError(
                f"Gemini API request failed: {safe_detail}"
            ) from exc
        except Exception as exc:
            safe_detail = self._scrub_secret(str(exc))
            raise LLMProviderError(
                f"Unexpected error calling Gemini API: {safe_detail}"
            ) from exc

        output_text = getattr(interaction, "output_text", None)
        if not isinstance(output_text, str) or not output_text.strip():
            raise LLMProviderError(
                "Gemini API returned an empty or non-text response."
            )

        return output_text.strip()
