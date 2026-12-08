"""Phase 1 foundation tests for FastAPI backend and configuration loading."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.backend.main import app, create_app
from app.core.config import Settings, get_settings


def test_fastapi_app_imports_and_creates() -> None:
    """The FastAPI application should import cleanly and expose a factory."""
    assert isinstance(app, FastAPI)
    created = create_app()
    assert isinstance(created, FastAPI)


def test_health_endpoint_returns_ok_and_expected_structure() -> None:
    """GET /health should return HTTP 200 with the expected JSON contract."""
    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()

    expected_keys = {
        "status",
        "service",
        "institution",
        "environment",
        "version",
        "gemini_model",
    }
    assert set(payload.keys()) == expected_keys
    assert payload["status"] == "ok"
    assert payload["institution"] == "Northfield Institute"
    assert payload["service"] == "Policy Desk Assistant API"
    assert isinstance(payload["environment"], str) and payload["environment"]
    assert isinstance(payload["version"], str) and payload["version"]
    assert isinstance(payload["gemini_model"], str) and payload["gemini_model"]


def test_configuration_loads_env_without_exposing_secrets(monkeypatch) -> None:
    """Settings should load environment variables while keeping API keys masked."""
    fake_secret = "test-only-dummy-secret-value-12345"
    monkeypatch.setenv("APP_ENV", "testing")
    monkeypatch.setenv("GEMINI_API_KEY", fake_secret)
    monkeypatch.setenv("GEMINI_MODEL_ID", "gemini-3.8-flash")
    monkeypatch.setenv("BACKEND_URL", "http://127.0.0.1:8000")
    monkeypatch.setenv("CONTEXT_TOKEN_BUDGET", "4096")

    get_settings.cache_clear()
    try:
        settings = Settings(_env_file=None)
        assert settings.app_env == "testing"
        assert settings.gemini_model_id == "gemini-3.8-flash"
        assert settings.backend_url == "http://127.0.0.1:8000"
        assert settings.context_token_budget == 4096
        assert settings.has_gemini_api_key() is True

        # Ensure the secret never leaks in string representations or public summaries
        assert fake_secret not in str(settings)
        assert fake_secret not in repr(settings)
        summary = settings.public_summary()
        assert fake_secret not in str(summary)
        assert summary["gemini_api_key_configured"] is True
    finally:
        get_settings.cache_clear()


def test_placeholder_api_key_treated_as_unconfigured(monkeypatch) -> None:
    """Placeholder or missing GEMINI_API_KEY should report as not configured."""
    monkeypatch.setenv("GEMINI_API_KEY", "your-gemini-api-key-here")
    settings_placeholder = Settings(_env_file=None)
    assert settings_placeholder.has_gemini_api_key() is False

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    settings_missing = Settings(_env_file=None)
    assert settings_missing.has_gemini_api_key() is False
