# Chat Backend Failure — Diagnostic and Fix Report

**Project:** Policy Desk Assistant (Northfield Institute — Fictional)  
**Branch:** `fix/phase-4-chat-timeout-and-diagnostics` (created from Phase 4 commit `052687e`)  
**Status:** Root Cause Confirmed, Minimal Fix Implemented and Verified  

---

## 1. Root Cause

The failure was caused by a **frontend HTTP read timeout (`45.0s`) combined with silent exception masking**, triggered by high live latency from `gemini-3.8-flash` (which took **85.0 seconds** for `"hi"` and **140.19 seconds** for a live attendance policy query):

1. **Premature Frontend Timeout:** `ask_backend_policy()` in `app/frontend/streamlit_app.py` called `httpx.post(url, json=payload, timeout=45.0)`. Because the live `gemini-3.8-flash` call took 85.0 seconds, `httpx.post` raised `httpx.ReadTimeout` at 45 seconds—before FastAPI finished generating the response.
2. **Swallowed Exception / Misleading Message:** `ask_backend_policy()` caught `except (httpx.HTTPError, ValueError): pass` and returned one generic fallback message (*"The Policy Desk backend service could not be reached or returned an unexpected error..."*), hiding the `ReadTimeout` and making the backend look unreachable.
3. **Why `POST /api/chat/ask` Did Not Appear in Uvicorn Logs:** Uvicorn prints its HTTP access log line only *after* a route handler returns. When Streamlit timed out at 45s and displayed the fallback, FastAPI was still waiting on Gemini (and had no request-entry log line).
4. **Unnecessary Gemini Call for Simple Greetings:** Pure greetings such as `"hi"` went through keyword retrieval (`no_relevant_source`) and still triggered a full 85-second live Gemini API call.

---

## 2. Diagnostic Evidence

All checks were executed locally against the actual FastAPI app and local `.env` configuration (no API key was printed or exposed):

| Check | Result |
| --- | --- |
| **Environment & Settings** | `Settings.has_gemini_api_key() == True`; `gemini_model_id == "gemini-3.8-flash"`; `backend_url == "http://127.0.0.1:8000"` |
| **Registered FastAPI Routes** | `['/health', '/api/retrieval/search', '/api/chat/ask']` — `/api/chat/ask` was properly registered |
| **Live `POST /api/chat/ask` with `{"question": "hi", "history": []}` (pre-fix)** | Returned **HTTP 200** in **85.0 seconds** with valid 4-field JSON (`sources: []`, `confidence: "low"`, `escalate_to_human: false`) — proving the backend, Gemini SDK, and JSON validator succeeded, but exceeded Streamlit's 45.0s timeout |
| **Live Gemini 3.8 Flash policy query (`"What is the minimum attendance requirement?"`, `thinking_level="low"`)** | Returned **valid 4-field JSON** in **140.19 seconds** with exact citations (`Attendance Policy` Sections `2.1` and `4.2`, `confidence: "high"`, `escalate_to_human: false`) |

---

## 3. Exact Execution Path Where Failure Occurred

```text
Streamlit chat_input ("hi")
  └─► app/frontend/streamlit_app.py :: ask_backend_policy()
        └─► httpx.post("http://127.0.0.1:8000/api/chat/ask", timeout=45.0)
              ├── FastAPI received request -> PolicyRetrievalEngine.search("hi") -> no_relevant_source
              ├── ContextBuilder.build() -> valid empty-passage context
              ├── GeminiService.generate_structured_response() -> live call took 85.0s
              └── AT t = 45.0s: httpx.post raised httpx.ReadTimeout
                    └─► caught by `except (httpx.HTTPError, ValueError): pass`
                          └─► displayed generic "backend service could not be reached" fallback
```

---

## 4. Files Inspected

- `app/frontend/streamlit_app.py`
- `app/backend/main.py`
- `app/backend/api/chat.py`
- `app/services/assistant.py`
- `app/services/context/builder.py`
- `app/services/llm/gemini_service.py`
- `app/services/response_validation.py`
- `app/core/config.py`
- `.env.example`
- `requirements.txt`
- `run.ps1`

---

## 5. Files Changed

- `app/core/config.py` — Added `backend_request_timeout_seconds` setting (default `180.0`, range `5.0`–`600.0`).
- `.env.example` — Documented `BACKEND_REQUEST_TIMEOUT_SECONDS=180`.
- `app/frontend/streamlit_app.py` — Replaced hardcoded `45.0s` timeout with configurable `settings.backend_request_timeout_seconds` (`180.0s`) and separated error handling/logging for `TimeoutException`, `ConnectError`, `HTTPStatusError`, and malformed JSON.
- `app/services/llm/gemini_service.py` — Added `"thinking_level": "low"` to `generation_config` per official Gemini 3.8 Flash documentation to minimize unnecessary reasoning overhead while preserving `gemini-3.8-flash`.
- `app/services/assistant.py` — Added a strict, deterministic pure-greeting handler (`is_simple_greeting` / `build_greeting_response`) and minimal secret-safe operational logging (`chat_outcome` category, escalation status, elapsed time, error class).
- `app/backend/api/chat.py` — Added minimal secret-safe request-entry log (`POST /api/chat/ask received`).
- `tests/test_phase4.py` — Added 7 targeted regression tests for pure greetings, mixed greeting + policy questions, no-relevant-policy queries, frontend timeout/connect/HTTP error classification, and `thinking_level="low"`.

No Phase 2 policy documents were modified. No `.env` file, real API key, or `LICENSE` file was committed.

---

## 6. Corrections Made (Summary)

1. **Configurable 180s Frontend Timeout:** Prevents premature `httpx.ReadTimeout` during live `gemini-3.8-flash` calls (observed at 85–140s).
2. **Explicit Frontend Error Classification:** Distinguishes timeout, connection failure, HTTP status errors, and unexpected payloads with safe user messages and terminal warnings.
3. **Minimal Secret-Safe Backend Logging:** Logs `POST /api/chat/ask` receipt and outcome categories to the backend terminal without logging API keys, secrets, full conversations, or confidential data (`SEC-05`).
4. **Deterministic Pure-Greeting Handler:** Responds immediately (<1ms) to pure greetings (`"hi"`, `"hello"`, `"good morning"`, etc.) as the Northfield Institute Policy Desk Assistant with `sources: []`, `confidence: "high"`, `escalate_to_human: false`, without calling Gemini or acting as a general-purpose chatbot. Mixed messages containing a policy question still route through retrieval and Gemini.
5. **Gemini 3.8 Flash `thinking_level="low"`:** Configured in `generation_config` to avoid unnecessary reasoning depth on routine policy Q&A.

---

## 7. Automated Tests Executed & Results

Command executed:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

Result: **74 passed, 0 failed** (0 warnings; zero live paid calls in pytest):
- `tests/test_foundation.py`: **4 / 4 passed**
- `tests/test_knowledge_base.py`: **6 / 6 passed**
- `tests/test_retrieval.py`: **24 / 24 passed**
- `tests/test_phase4.py`: **40 / 40 passed** (33 original + 7 new regression tests)

---

## 8. Real Gemini API Verification

- **Verified:** Yes. Two live API calls were executed during diagnosis against `gemini-3.8-flash` via the local `.env` configuration (no key exposed):
  1. `"hi"` (pre-fix): HTTP 200 in `85.0s`, valid 4-field JSON.
  2. `"What is the minimum attendance requirement?"` (with `thinking_level="low"`): valid 4-field JSON in `140.19s`, accurately citing `Attendance Policy` Sections `2.1` and `4.2` (`confidence: "high"`, `escalate_to_human: false`).

---

## 9. Remaining Limitations

- **Live `gemini-3.8-flash` Latency:** Even with `thinking_level="low"`, live responses on `gemini-3.8-flash` took ~85–140 seconds in this environment. The 180-second configurable timeout (`BACKEND_REQUEST_TIMEOUT_SECONDS`) prevents false failures, though users will see the loading spinner while waiting for live policy queries.
- **Model Unchanged:** Per approved decision `TECH-04`, `gemini-3.8-flash` was not substituted. If faster interactive latency is desired later, model selection can be reviewed and approved explicitly via `GEMINI_MODEL_ID`.
