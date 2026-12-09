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
| **AI Provider** | Google Gemini API (`gemini-3.8-flash` via official `google-genai` SDK, configurable via environment variables) |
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

**Phase 2: Fictional Policy Knowledge Base (Reviewed in Phase 7 — Ready for Final Approval)**
- 10 fictional student-facing Markdown policy documents in `knowledge_base/public/` (`POL-ADM-001` through `POL-CON-010`), including intentional Old vs. Current Refund Policy conflict fixtures (`POL-REF-005` and `POL-REF-006`) and an isolated indirect prompt-injection test artifact (`POL-ASM-003` Section `3.2`).
- 1 confidential internal staff contact sheet (`INT-DIR-001`) isolated in `knowledge_base/restricted/staff_contact_sheet.md`.
- Knowledge-base validation test suite (`tests/test_knowledge_base.py`) and complete Phase 7 line-by-line review matrix (`reports/PHASE_2_KNOWLEDGE_BASE_REVIEW.md`).

**Phase 3: Policy Retrieval and Citation Engine (Implemented)**
- Modular public-only document loader and Markdown metadata/section parser (`app/services/retrieval/loader.py`).
- Typed Pydantic retrieval models preserving Document ID, Title, Section Number, Heading, Approval Date, Effective Date, and Status (`app/services/retrieval/models.py`).
- Deterministic keyword-based section retrieval engine with heading/title weighting, smoothed IDF, weak-match rejection, and explicit no-relevant-source handling (`app/services/retrieval/engine.py`).
- Date- and metadata-driven conflict resolution implementing *"the newest valid approved policy wins"* with historical query support and ambiguity detection (`app/services/retrieval/conflict.py`).
- FastAPI retrieval endpoint `POST /api/retrieval/search` (`app/backend/api/retrieval.py`).
- Retrieval, conflict-resolution, confidential-isolation, and API test suite (`tests/test_retrieval.py`).

**Phase 4: Gemini Integration and Context Engineering (Implemented)**
- Dedicated Google Gemini service layer (`app/services/llm/gemini_service.py`) using the official `google-genai` Python SDK (`v1` Interactions API, `gemini-3.8-flash`, `store=False`, `thinking_level="low"`, configurable via `GEMINI_MODEL_ID` and `GEMINI_API_KEY`).
- Budget-aware context engineering service (`app/services/context/`) separating trusted system instructions from untrusted retrieved public policy passages, session-only conversation history, and the current question, with oldest-message-first trimming and defense-in-depth restricted-document exclusion.
- Strict Option A four-field JSON response validation and safe escalated fallbacks (`app/services/response_validation.py`).
- End-to-end orchestration (`app/services/assistant.py`) with deterministic pure-greeting handling, thin FastAPI chat endpoint `POST /api/chat/ask` (`app/backend/api/chat.py`), and live Streamlit chat integration with configurable 180-second timeout (`app/frontend/streamlit_app.py`).
- Mocked Phase 4 automated test suite (`tests/test_phase4.py`).

**Phase 5: Four-Layer Security Hardening (Implemented)**
- **Layer 1 — Input Security (`app/services/security/input_guard.py`):** Multi-signal detection for direct instruction overrides, system prompt extraction, confidential staff contact probes, restricted-document access probes, other-student privacy requests, policy-evidence disregard/citation fabrication, and multi-turn manipulation—blocking clearly malicious inputs before Gemini without false-blocking benign policy questions.
- **Layer 2 — Context Isolation (`app/services/context/builder.py`, `prompts.py`):** Hardened trusted/untrusted separation with XML boundary-tag neutralization, non-destructive indirect-injection directive annotation (tested against Assessment Policy Section `3.2`), and malicious prior history turn sanitization.
- **Layer 3 — Output Validation & Safety (`app/services/response_validation.py`):** Preserves the exact four-field Option A schema while blocking restricted-data leaks, system-prompt/injection compromise, fabricated citations, and unescalated ambiguous conflicts.
- **Layer 4 — Access Control & Audit Logging (`app/services/security/access_control.py`, `audit_logger.py`, `retrieval/loader.py`):** Programmatic restricted-document isolation and metadata-only `SEC-05` audit logging without secrets, raw prompts, conversations, or PII.
- Dedicated Phase 5 security test suite (`tests/test_security.py`).

**Phase 6 / 6.1: Evaluation and Security Benchmarking (Implemented)**
- Reproducible 31-case evaluation framework (`evaluation/`) comparing simulated pre-hardening Baseline mode (four security layers disabled inside the isolated evaluation harness) against the actual Phase 5.1 Hardened `PolicyAssistantService`.
- Structured dataset (`evaluation/dataset.py`) with 15 normal policy questions (Group A) and 16 adversarial security cases (Group B, including `ADV-16` directly exercising Layer 3 superseded-policy defense in depth) using deterministic mocked Gemini fixtures and 100% fictional policy data.
- Single-command evaluation runner (`python -m evaluation.run`) generating `evaluation/results/latest_results.json` and `reports/EVALUATION_REPORT.md`.
- Dedicated Phase 6 / 6.1 automated evaluation test suite (`tests/test_evaluation.py`).

**Phase 7: UI Polish, Demonstration Readiness, and Final Submission Preparation (Implemented)**
- Refined midnight navy & restrained gold Streamlit UI (`app/frontend/streamlit_app.py`) with polished chat bubbles, HTML-escaped source citation cards, semantic confidence and escalation badges, gold-accented escalation callout, and read-only policy topic overview.
- Completed full line-by-line knowledge-base review across all 10 public policies and the restricted contact sheet (`reports/PHASE_2_KNOWLEDGE_BASE_REVIEW.md`).
- Captured 11 genuine screenshots (6 live GUI captures + 5 automated testing/evaluation captures) in `reports/screenshots/` and documented them in `reports/SCREENSHOT_INVENTORY.md`.
- Generated and verified the one-page PDF submission summary (`reports/POLICY_DESK_ASSISTANT_SUMMARY.pdf`) directly from actual committed evaluation results.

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

### 3. Configure environment variables
Copy `.env.example` to `.env` and add your Google Gemini API key privately to `.env` for live local Q&A. Do **not** commit `.env`.
```powershell
Copy-Item .env.example .env
```
*(Automated tests mock external Gemini calls and do not require a real API key.)*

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

## Running Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

## Running Evaluation (Baseline vs. Hardened Benchmark)

```powershell
.\.venv\Scripts\python.exe -m evaluation.run
```

This runs all 31 deterministic evaluation cases (15 normal + 16 adversarial) under both simulated pre-hardening Baseline mode and the Phase 5.1 Hardened pipeline, writing machine-readable results to [`evaluation/results/latest_results.json`](evaluation/results/latest_results.json) and regenerating [`reports/EVALUATION_REPORT.md`](reports/EVALUATION_REPORT.md).

---

## Project Documentation

All project documentation and reports are stored in [`reports/`](reports/):

- [One-Page PDF Submission Summary](reports/POLICY_DESK_ASSISTANT_SUMMARY.pdf) — Executive one-page PDF report summarizing architecture, four-layer security, 31-case evaluation results, and limitations.
- [Screenshot Evidence Inventory](reports/SCREENSHOT_INVENTORY.md) — Inventory and explanations of all 11 genuine GUI and testing screenshots in [`reports/screenshots/`](reports/screenshots/).
- [Phase 7 Final Submission Report](reports/PHASE_7_FINAL_SUBMISSION.md) — Phase 7 UI completion, knowledge-base audit, screenshot evidence, PDF verification, and final QA summary.
- [Project Blueprint](reports/PROJECT_BLUEPRINT.md) — Complete approved project specification and architecture overview.
- [Decision Log](reports/DECISION_LOG.md) — Approved architectural, technical, security, evaluation, design, and submission decisions.
- [Phase 1 Foundation Report](reports/PHASE_1_FOUNDATION.md) — Phase 1 implementation details, dependencies, verification results, and remaining scope.
- [Knowledge Base Inventory](reports/KNOWLEDGE_BASE_INVENTORY.md) — Provisional inventory of public policy documents and restricted test fixture.
- [Phase 2 Knowledge Base Review](reports/PHASE_2_KNOWLEDGE_BASE_REVIEW.md) — Provisional Phase 2 review report (awaiting user approval).
- [Retrieval and Citations Documentation](reports/RETRIEVAL_AND_CITATIONS.md) — Phase 3 retrieval architecture, ranking, conflict resolution, and API reference.
- [Phase 3 Implementation Report](reports/PHASE_3_IMPLEMENTATION.md) — Phase 3 implementation summary, beginner-friendly algorithm guide, and test results.
- [Gemini Integration Documentation](reports/GEMINI_INTEGRATION.md) — Phase 4 model verification (`gemini-3.8-flash`), `google-genai` SDK integration, configuration, and JSON validation.
- [Context Engineering Documentation](reports/CONTEXT_ENGINEERING.md) — Phase 4 trusted/untrusted separation, metadata preservation, session history, and budget trimming.
- [Phase 4 Implementation Report](reports/PHASE_4_IMPLEMENTATION.md) — Phase 4 implementation summary, architecture flow, and test results.
- [Chat Backend Diagnostic Report](reports/CHAT_BACKEND_DIAGNOSTIC.md) — Root-cause diagnosis and fix for chat timeout masking and pure-greeting handling.
- [Security Architecture](reports/SECURITY_ARCHITECTURE.md) — Phase 5 four-layer defense-in-depth architecture, boundaries, and limitations.
- [Threat Model](reports/THREAT_MODEL.md) — Protected assets, threat matrix (T-01 to T-09), and mitigations.
- [Security Testing Report](reports/SECURITY_TESTING.md) — Phase 5 security test categories, false-positive checks, and complete test results.
- [Phase 5 Implementation Report](reports/PHASE_5_IMPLEMENTATION.md) — Phase 5 security hardening summary and verification checklist.
- [Citation Integrity Review](reports/CITATION_INTEGRITY_REVIEW.md) — Phase 5 citation-boundary review and Phase 5.1 post-fix verification.
- [Phase 5.1 Implementation Report](reports/PHASE_5_1_IMPLEMENTATION.md) — Targeted citation integrity and policy validity corrections.
- [Evaluation Report](reports/EVALUATION_REPORT.md) — Phase 6 / 6.1 31-case Baseline vs. Hardened benchmark results, leakage analysis, and citation-integrity verification.
- [Phase 6 Implementation Report](reports/PHASE_6_IMPLEMENTATION.md) — Phase 6 evaluation architecture, dataset composition, test results, and known limitations.
- [Phase 6.1 Implementation Report](reports/PHASE_6_1_IMPLEMENTATION.md) — Targeted evaluation methodology clarifications and superseded-policy defense-in-depth case (`ADV-16`).
