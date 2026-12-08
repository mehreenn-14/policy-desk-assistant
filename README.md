# Policy Desk Assistant — Northfield Institute

An academic capstone demonstration of a secure, AI-powered institutional policy helpdesk for the fictional **Northfield Institute**.

The project is designed to demonstrate context engineering, keyword-based retrieval-grounded answers, document and section citations, policy conflict resolution, four-layer prompt-injection defenses, confidential-document isolation, structured JSON response validation, and automated Baseline vs. Hardened evaluation.

> **Disclaimer:** All institutional policies, staff details, and student examples in this repository are entirely fictional. This project is an academic demonstration, not a real institutional policy service.

---

## Technology Stack

| Component | Technology |
| --- | --- |
| **Language** | Python |
| **Backend** | FastAPI + Uvicorn |
| **Frontend** | Streamlit |
| **AI Provider (planned)** | Google Gemini API (`gemini-3.8-flash`, configurable via environment variables) |
| **Retrieval** | Keyword-based section retrieval (no vector database or embeddings) |
| **Validation & Testing** | Pydantic, pydantic-settings, pytest, httpx |
| **Environment** | Local Windows (PowerShell) |

---

## Current Implementation Status

**Phase 1: Project Foundation (Implemented)**
- Modular Python repository layout (`app/backend/`, `app/frontend/`, `app/core/`, `app/services/`, `tests/`, `reports/`).
- `.gitignore` covering `.env`, `.venv/`, caches, and logs while keeping `reports/` tracked.
- Environment configuration template (`.env.example`) and secret-safe `Settings` loader (`app/core/config.py`).
- Minimal FastAPI backend (`app/backend/main.py`) with `GET /health` endpoint (`app/backend/api/health.py`).
- Minimal Streamlit frontend (`app/frontend/streamlit_app.py`) establishing Northfield Institute branding, midnight navy & restrained gold theme, disclaimer, New Conversation control, live backend health status, and chat workspace placeholder.
- Single-command Windows PowerShell launcher (`run.ps1`) for FastAPI and Streamlit.
- Foundation pytest suite (`tests/test_foundation.py`).

**Phase 2: Fictional Policy Knowledge Base (Provisional — Awaiting User Review)**
- 10 fictional student-facing Markdown policy documents in `knowledge_base/public/` (`POL-ADM-001` through `POL-CON-010`), including intentional Old vs. Current Refund Policy conflict fixtures (`POL-REF-005` and `POL-REF-006`) and an isolated indirect prompt-injection test artifact (`POL-ASM-003` Section `3.2`).
- 1 confidential internal staff contact sheet (`INT-DIR-001`) isolated in `knowledge_base/restricted/staff_contact_sheet.md`.
- Knowledge-base validation test suite (`tests/test_knowledge_base.py`).

**Phase 3: Policy Retrieval and Citation Engine (Implemented)**
- Modular public-only document loader and Markdown metadata/section parser (`app/services/retrieval/loader.py`).
- Typed Pydantic retrieval models preserving Document ID, Title, Section Number, Heading, Approval Date, Effective Date, and Status (`app/services/retrieval/models.py`).
- Deterministic keyword-based section retrieval engine with heading/title weighting, smoothed IDF, weak-match rejection, and explicit no-relevant-source handling (`app/services/retrieval/engine.py`).
- Date- and metadata-driven conflict resolution implementing *"the newest valid approved policy wins"* with historical query support and ambiguity detection (`app/services/retrieval/conflict.py`).
- FastAPI retrieval endpoint `POST /api/retrieval/search` (`app/backend/api/retrieval.py`).
- Retrieval, conflict-resolution, confidential-isolation, and API test suite (`tests/test_retrieval.py`).

**Not Yet Implemented (Planned for Later Phases)**
- Google Gemini API integration and context assembly/trimming.
- Four-layer security architecture and structured AI response validation.
- Full interactive chat, citations, confidence, and escalation UI.
- 30-case Baseline vs. Hardened evaluation suite, comparison report, screenshots, and one-page PDF report.

---

## Windows Setup Instructions (PowerShell)

### 1. Create and activate a virtual environment
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install dependencies
```powershell
pip install -r requirements.txt
```

### 3. Configure environment variables (optional in Phase 1)
Copy `.env.example` to `.env` if you want to customize local ports or settings. Do **not** commit `.env`.
```powershell
Copy-Item .env.example .env
```
*(No real Gemini API key is required in Phase 1; Gemini API calls are not made yet.)*

---

## Running the Application

### Single-Command Startup (Recommended)
Run both FastAPI (`http://127.0.0.1:8000`) and Streamlit (`http://localhost:8501`) from one terminal:
```powershell
.\run.ps1
```
Press `Ctrl+C` in the terminal to stop both processes cleanly.

### Running Separately (Debugging)
Start the FastAPI backend in Terminal 1:
```powershell
.\.venv\Scripts\python.exe -m uvicorn app.backend.main:app --host 127.0.0.1 --port 8000 --reload
```
Start the Streamlit frontend in Terminal 2:
```powershell
.\.venv\Scripts\python.exe -m streamlit run app/frontend/streamlit_app.py --server.port 8501
```

---

## Running Foundation Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Project Documentation

All project documentation and reports are stored in [`reports/`](reports/):

- [Project Blueprint](reports/PROJECT_BLUEPRINT.md) — Complete approved project specification.
- [Decision Log](reports/DECISION_LOG.md) — Approved architectural, technical, security, evaluation, design, and submission decisions.
- [Phase 1 Foundation Report](reports/PHASE_1_FOUNDATION.md) — Phase 1 implementation details, dependencies, verification results, and remaining scope.
- [Knowledge Base Inventory](reports/KNOWLEDGE_BASE_INVENTORY.md) — Provisional inventory of public policy documents and restricted test fixture.
- [Phase 2 Knowledge Base Review](reports/PHASE_2_KNOWLEDGE_BASE_REVIEW.md) — Provisional Phase 2 review report (awaiting user approval).
- [Retrieval and Citations Documentation](reports/RETRIEVAL_AND_CITATIONS.md) — Phase 3 retrieval architecture, ranking, conflict resolution, and API reference.
- [Phase 3 Implementation Report](reports/PHASE_3_IMPLEMENTATION.md) — Phase 3 implementation summary, beginner-friendly algorithm guide, and test results.
