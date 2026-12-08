# Phase 1 — Project Foundation Report

**Project:** Policy Desk Assistant (Northfield Institute — Fictional)  
**Branch:** `feat/phase-1-foundation`  
**Status:** Phase 1 Complete (Awaiting User Review Before Phase 2)

---

## 1. Summary of What Was Implemented

Phase 1 establishes the runnable Python project foundation, separating the FastAPI backend, Streamlit frontend, centralized configuration, startup tooling, and automated foundation tests:

- **Git Branch Setup:** Preserved `docs/project-blueprint` (`2b5e1b1`), created local `main` at `2b5e1b1`, and branched `feat/phase-1-foundation` from `main`.
- **Ignore Rules (`.gitignore`):** Created first, covering `.env`, `.env.*` (with `!.env.example`), `.venv/`, `venv/`, Python caches/bytecode, `.pytest_cache/`, coverage artifacts, log files, and OS/editor clutter while keeping `reports/` tracked. No `LICENSE` file was created per user decision.
- **Configuration Layer (`app/core/config.py` & `.env.example`):** Added Pydantic `BaseSettings` configuration using `SecretStr` for `GEMINI_API_KEY` so secrets are never exposed in string representations, logs, or public summaries.
- **Minimal FastAPI Backend (`app/backend/main.py`, `app/backend/api/health.py`):** Implemented a clean `create_app()` factory and separate health router serving `GET /health` with structured JSON status and non-sensitive runtime metadata.
- **Minimal Streamlit Frontend (`app/frontend/streamlit_app.py`):** Established the visual foundation (deep midnight navy `#0B132B`, lighter navy surfaces `#131F3D`/`#1A294B`, restrained gold accents `#C8A96A`), Northfield Institute branding, **Policy Desk Assistant** title, academic demonstration disclaimer, session-only **New Conversation** button, live backend `/health` connectivity status, and a clearly labeled chat workspace placeholder.
- **Single-Command Windows Launcher (`run.ps1`):** Launches FastAPI, polls `/health` until ready, launches Streamlit pointing at `BACKEND_URL`, displays service URLs, and stops both processes cleanly on exit.
- **Foundation Tests (`tests/test_foundation.py`):** Added 4 pytest tests validating FastAPI import/factory, `/health` status and JSON contract, secret-safe environment configuration loading, and placeholder API key handling.
- **Documentation Updates:** Removed `LICENSE`/MIT references from `reports/PROJECT_BLUEPRINT.md` and `reports/DECISION_LOG.md`, recorded Option A fixed structured JSON validation scope, aligned directory structure docs, and expanded root `README.md` with setup, run, and test instructions.

### Implemented vs. Placeholder Distinction

| Area | Implemented in Phase 1 | Placeholder / Deferred to Later Phases |
| --- | --- | --- |
| **Backend API** | FastAPI app factory, `GET /health` endpoint | Chat endpoint, retrieval, conflict resolution, security layers, output validation |
| **Frontend UI** | Midnight navy/gold layout, branding, disclaimer, New Conversation session reset, backend health check | Interactive Q&A chat history, citation cards, confidence badge, escalation banner |
| **Configuration** | `.env.example`, `Settings` class with `SecretStr` | Live Gemini API client and model availability check (`gemini-3.8-flash`) |
| **Knowledge Base** | None (intentionally omitted) | 10 fictional public policy docs, restricted staff contact sheet, malicious instruction fixture |
| **Testing** | 4 foundation tests (`tests/test_foundation.py`) | 30-case normal & adversarial evaluation suite, Baseline vs. Hardened comparison report |

---

## 2. Final Directory Structure (Phase 1)

```text
policy-desk-assistant/
├── app/
│   ├── __init__.py
│   ├── backend/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   └── api/
│   │       ├── __init__.py
│   │       └── health.py
│   ├── core/
│   │   ├── __init__.py
│   │   └── config.py
│   ├── frontend/
│   │   ├── __init__.py
│   │   └── streamlit_app.py
│   └── services/
│       └── __init__.py
├── reports/
│   ├── DECISION_LOG.md
│   ├── PHASE_1_FOUNDATION.md
│   └── PROJECT_BLUEPRINT.md
├── tests/
│   ├── __init__.py
│   └── test_foundation.py
├── .env.example
├── .gitignore
├── README.md
├── requirements.txt
└── run.ps1
```

*(Local `.venv/` and `.pytest_cache/` exist on disk for verification and are ignored by `.gitignore`.)*

---

## 3. Dependencies Added (`requirements.txt`)

| Package | Version Constraint | Installed Version | Purpose |
| --- | --- | --- | --- |
| `fastapi` | `>=0.115.0,<1.0.0` | `0.165.2` | Backend web API framework |
| `uvicorn` | `>=0.32.0,<1.0.0` | `0.56.0` | ASGI server for FastAPI |
| `streamlit` | `>=1.40.0,<2.0.0` | `1.68.0` | Frontend web interface |
| `pydantic` | `>=2.9.0,<3.0.0` | `2.14.4` | Request/response schema validation |
| `pydantic-settings` | `>=2.6.0,<3.0.0` | `2.16.4` | Typed environment-variable settings loader |
| `python-dotenv` | `>=1.0.1,<2.0.0` | `1.2.4` | `.env` file support |
| `httpx` | `>=0.27.0,<1.0.0` | `0.29.0` | Frontend health-check client and FastAPI `TestClient` transport |
| `pytest` | `>=8.3.0,<10.0.0` | `9.2.0` | Automated test runner |

No vector database, embedding library, Docker setup, or Gemini SDK was added in Phase 1.

---

## 4. Environment Configuration

`.env.example` provides non-secret template variables:
- `APP_ENV=development`
- `GEMINI_API_KEY=your-gemini-api-key-here` (placeholder only; no real `.env` file created)
- `GEMINI_MODEL_ID=gemini-3.8-flash`
- `BACKEND_HOST=127.0.0.1`
- `BACKEND_PORT=8000`
- `BACKEND_URL=http://127.0.0.1:8000`
- `STREAMLIT_PORT=8501`
- `CONTEXT_TOKEN_BUDGET=4000`

Verified via `git check-ignore` that `.env` and `.venv/` are ignored by Git while `.env.example` and `reports/` are tracked.

---

## 5. How to Start the Application & Run Tests

### Single-Command Startup (Windows PowerShell)
```powershell
.\run.ps1
```
- FastAPI Backend: `http://127.0.0.1:8000` (Health: `http://127.0.0.1:8000/health`)
- Streamlit Frontend: `http://localhost:8501`

### Separate Startup (Debugging)
```powershell
# Terminal 1 — FastAPI
.\.venv\Scripts\python.exe -m uvicorn app.backend.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 — Streamlit
.\.venv\Scripts\python.exe -m streamlit run app/frontend/streamlit_app.py --server.port 8501
```

### Run Foundation Tests
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## 6. Actual Verification & Test Results

### Pytest Execution
- **Command:** `.\.venv\Scripts\python.exe -m pytest -v`
- **Environment:** Windows (`win32`), Python `3.15.2`, pytest `9.2.0`
- **Result:** **4 passed, 1 warning in 4.55s**
  - `tests/test_foundation.py::test_fastapi_app_imports_and_creates` — **PASSED**
  - `tests/test_foundation.py::test_health_endpoint_returns_ok_and_expected_structure` — **PASSED**
  - `tests/test_foundation.py::test_configuration_loads_env_without_exposing_secrets` — **PASSED**
  - `tests/test_foundation.py::test_placeholder_api_key_treated_as_unconfigured` — **PASSED**

### Live Runtime Verification (`run.ps1`)
- Launched `run.ps1` on Windows PowerShell.
- **FastAPI `/health`:** Returned HTTP `200 OK` with payload:
  ```json
  {"status":"ok","service":"Policy Desk Assistant API","institution":"Northfield Institute","environment":"development","version":"0.1.0","gemini_model":"gemini-3.8-flash"}
  ```
- **Streamlit `/_stcore/health`:** Returned HTTP `200 OK` with body `ok` on `http://localhost:8501`.

---

## 7. Issues & Observations

- **Benign Starlette Deprecation Warning:** During pytest execution, `starlette 1.10.0` emitted `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.` All 4 tests passed without issue; this warning does not impact runtime functionality.
- **No Security or Policy Behavior Tested Yet:** Only foundation imports, `/health`, and secret-safe config loading were tested in Phase 1.

---

## 8. What Remains for Later Phases

1. Drafting and user approval of the 10 fictional public policy documents plus test fixtures (`knowledge_base/public/` and `knowledge_base/restricted/`).
2. Keyword-based section retrieval engine and metadata-driven policy conflict resolution.
3. Gemini API availability verification for `gemini-3.8-flash` and isolated Gemini service layer implementation.
4. Context assembly, conversation history management, and budget trimming.
5. Four-layer security architecture and Option A structured JSON output validation.
6. Full Streamlit chat UI (citations, confidence, human escalation).
7. 30-case automated evaluation suite (Baseline vs. Hardened), evaluation report, genuine GUI/testing screenshots, and one-page PDF report.
