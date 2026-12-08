"""Custom exceptions for external LLM provider integration."""

from __future__ import annotations


class LLMServiceError(RuntimeError):
    """Base exception for LLM service layer failures."""


class LLMConfigurationError(LLMServiceError):
    """Raised when required provider configuration (e.g., API key or model ID) is missing."""


class LLMProviderError(LLMServiceError):
    """Raised when the external LLM provider fails, times out, or returns empty output."""
