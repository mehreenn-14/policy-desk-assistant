# Gemini Integration — Technical Documentation

**Project:** Policy Desk Assistant (Northfield Institute — Fictional)  
**Branch:** `feat/phase-4-gemini-context`  
**Phase:** Phase 4 — Gemini Integration and Context Engineering  

This document records the pre-implementation model verification, official SDK integration design, environment configuration, error handling, and response validation for the Google Gemini service layer.

---

## 1. Pre-Implementation Model Verification

Before writing any Gemini integration code, the approved model ID (`gemini-3.8-flash`) was verified against current official Google Gemini API documentation (via the live Gemini API Docs MCP server and official Google AI Studio documentation):

| Verification Item | Result | Official Source |
| --- | --- | --- |
| **Exact Model ID** | `gemini-3.8-flash` (Generally Available / Stable as of September 2, 2026) | [Gemini 3.8 Flash Model Page](https://aistudio.google.com/docs/models/gemini-3.8-flash), [All Gemini Models](https://aistudio.google.com/docs/models) |
| **Text-Generation Support** | Supported (Inputs: Text, Image, Video, Audio, PDF; Output: Text; Input limit: 1,048,576 tokens; Output limit: 65,536 tokens) | [Gemini 3.8 Flash Model Page](https://aistudio.google.com/docs/models/gemini-3.8-flash), [Model Card](https://deepmind.google/models/model-cards/gemini-3-8-flash/) |
| **Structured Output Support** | Supported (JSON Schema via `response_format` with `"type": "text"` and `"mime_type": "application/json"`) | [Structured Output Guide](https://aistudio.google.com/docs/structured-output), [Interactions API Migration Guide (May 2026)](https://aistudio.google.com/docs/interactions-breaking-changes-may-2026) |
| **Recommended Python SDK** | `google-genai` (`>=3.5.0`; installed and verified with `google-genai==3.8.0`) | [Gemini API Quickstart](https://aistudio.google.com/docs/get-started), [Interactions API Overview](https://aistudio.google.com/docs/interactions-overview) |
| **Supported Integration Method** | `client.interactions.create(...)` on the GA `v1` Interactions API (`from google import genai`) | [Interactions API Overview](https://aistudio.google.com/docs/interactions-overview) |

Legacy SDK `google-generativeai` is deprecated and is **not** used.

---

## 2. Service Layer Architecture

All Google Gemini API calls are encapsulated inside `app/services/llm/`:

```text
app/services/llm/
├── __init__.py          # Public package exports
├── exceptions.py        # LLMServiceError, LLMConfigurationError, LLMProviderError
└── gemini_service.py    # LLMProvider protocol and GeminiService implementation
```

### Separation of Responsibilities
- **Streamlit frontend (`app/frontend/streamlit_app.py`)** never imports `google-genai` or calls Gemini directly; it communicates only with FastAPI over HTTP (`POST /api/chat/ask`).
- **FastAPI route handler (`app/backend/api/chat.py`)** remains thin and delegates all orchestration to `PolicyAssistantService` (`app/services/assistant.py`).
- **Replaceable Provider Interface:** `LLMProvider` (a Python `Protocol`) defines the minimal contract (`model_id` and `generate_structured_response(...)`), enabling Gemini to be mocked in tests or replaced in the future without rewriting retrieval, context building, or frontend code.

### Key SDK Call Parameters
`GeminiService.generate_structured_response(...)` calls `client.interactions.create(...)` with:
- `model`: read from `Settings.gemini_model_id` (default `gemini-3.8-flash`, configurable via `GEMINI_MODEL_ID`).
- `system_instruction`: trusted system prompt passed separately from untrusted `input`.
- `input`: untrusted user/policy/history payload assembled by `ContextBuilder`.
- `store=False`: disables server-side interaction retention to align with the project's session-only privacy requirement.
- `response_format`: `{"type": "text", "mime_type": "application/json", "schema": get_response_json_schema()}` enforcing the exact four-field Option A schema.
- `generation_config`: `{"temperature": 0.1}` for deterministic, evidence-grounded policy responses.

---

## 3. Environment Configuration & Secret Safety

Configuration is loaded through `app/core/config.py` (`Settings` using `pydantic-settings`):

| Variable | Purpose | Default / Example |
| --- | --- | --- |
| `GEMINI_API_KEY` | Google Gemini API key (`SecretStr`) | `your-gemini-api-key-here` (placeholder in `.env.example`) |
| `GEMINI_MODEL_ID` | Configurable Gemini model ID | `gemini-3.8-flash` |
| `CONTEXT_TOKEN_BUDGET` | Configurable approximate context token budget | `4000` |
| `PUBLIC_KNOWLEDGE_BASE_DIR` | Public-only policy directory | `knowledge_base/public` |

### Local Setup (Private API Key)
To test with a live Gemini API key locally on Windows PowerShell:
1. Copy `.env.example` to `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Open `.env` privately on your machine and replace `your-gemini-api-key-here` with your real Google AI Studio API key.
3. Never commit `.env` (it is ignored by `.gitignore`) and never paste real keys into chat or logs.

### Secret Protection
- `gemini_api_key` is stored as Pydantic `SecretStr` and masked in `str(settings)`, `repr(settings)`, and `settings.public_summary()`.
- `GeminiService._scrub_secret(...)` redacts the configured key from any exception string before raising `LLMProviderError`.

---

## 4. Error Handling and Option A JSON Response Validation

### Provider & Configuration Errors
- **Missing/placeholder `GEMINI_API_KEY` or blank `GEMINI_MODEL_ID`:** `GeminiService` raises `LLMConfigurationError`. `PolicyAssistantService` catches it and returns a safe, escalated fallback response (`confidence: "low"`, `escalate_to_human: true`, `sources: []`).
- **API / network / empty-output errors:** `GeminiService` catches `google.genai.errors.APIError` and unexpected client errors, raising `LLMProviderError`. `PolicyAssistantService` converts this to a safe, escalated fallback response.

### Strict Option A JSON Validation (`app/services/response_validation.py`)
Even with Gemini structured output enabled, every raw model response is strictly validated before reaching the user:
1. Valid JSON syntax representing a JSON object.
2. **Exact** four top-level fields: `answer`, `sources`, `confidence`, `escalate_to_human` (no missing fields, no extra fields).
3. Strict Python type checks: `answer` is a non-empty `str`; `sources` is a `list` of objects each containing exact non-empty `str` fields `document` and `section`; `confidence` is one of `"high"`, `"medium"`, or `"low"`; `escalate_to_human` is strictly `bool` (rejecting integers like `0`/`1` or strings like `"false"`).
4. **Safe Fallback:** Any malformed or schema-invalid output is rejected and replaced with `build_safe_fallback_response(...)` (`sources: []`, `confidence: "low"`, `escalate_to_human: true`) so invalid model output is never presented as a verified answer.

---

## 5. Known Limitations

- **No Live API Calls in Automated Tests:** All unit and integration tests mock `google-genai` so tests run offline and without paid API usage. Live response quality and prompt-injection resilience against real `gemini-3.8-flash` calls are deferred to the evaluation phase.
- **Option A Scope Only:** Response validation verifies JSON syntax, exact four fields, types, and allowed enum values. Cross-source consistency checking (Option B) is intentionally excluded per `TECH-07`.
- **No Four-Layer Input/Audit Hardening Yet:** Full Layer 1 input security filtering and Layer 4 audit logging are scheduled for the dedicated security-hardening phase.
