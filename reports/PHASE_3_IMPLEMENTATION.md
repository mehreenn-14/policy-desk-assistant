# Phase 3 Implementation Report — Policy Retrieval and Citation Engine

**Project:** Policy Desk Assistant (Northfield Institute — Fictional)  
**Branch:** `feat/phase-3-retrieval`  
**Status:** Implemented and Verified Locally (Awaiting User Review)  

---

## 1. Summary of Implementation

Phase 3 implemented a standalone, deterministic, keyword-based policy retrieval and citation engine in `app/services/retrieval/`, integrated it with the existing FastAPI backend via `POST /api/retrieval/search`, and verified it with 24 new automated tests alongside the 10 existing Phase 1 and Phase 2 regression tests.

Key capabilities delivered:
- **Public-only document loading** with strict boundary enforcement against `knowledge_base/restricted/`.
- **Markdown metadata and numbered-section parsing** preserving Document ID, Title, Category, Approval Date, Effective Date, Status, Section Number, Section Heading, and multi-paragraph text.
- **Explicit validation** for missing metadata, malformed dates, invalid date ordering, missing section identifiers, and duplicate Document IDs.
- **Deterministic keyword-based retrieval** (no embeddings, no vector database, no Gemini calls).
- **Date- and metadata-driven conflict resolution** implementing *"the newest valid approved policy wins"* while keeping superseded policies accessible for historical queries and flagging ambiguous or future-dated policies.
- **Explicit no-relevant-source and weak-match handling** so unrelated queries return `found: false` and `results: []`.

---

## 2. Files Created and Modified

### Files Created
- `app/services/retrieval/__init__.py` — Public package exports.
- `app/services/retrieval/models.py` — Typed Pydantic v2 models (`PolicyDocument`, `PolicySection`, `RetrievedPassage`, `ConflictResolutionInfo`, `RetrievalResponse`, `RetrievalStatus`, `DocumentValidationIssue`, `KnowledgeBaseLoadResult`).
- `app/services/retrieval/loader.py` — Public-directory loader, Markdown metadata/section parser, validation checks, and `PublicKnowledgeBaseError`.
- `app/services/retrieval/conflict.py` — Policy family grouping, historical-query detection, and latest-valid-policy conflict resolution.
- `app/services/retrieval/engine.py` — Keyword tokenizer, field-weighted BM25/IDF scorer, threshold filtering, and retrieval orchestration.
- `app/backend/api/retrieval.py` — FastAPI router exposing `POST /api/retrieval/search`.
- `tests/test_retrieval.py` — 24 unit and integration tests for loading, retrieval, conflict resolution, confidential isolation, and the FastAPI endpoint.
- `reports/RETRIEVAL_AND_CITATIONS.md` — Technical reference documentation for the retrieval and citation engine.
- `reports/PHASE_3_IMPLEMENTATION.md` — This Phase 3 implementation report.

### Files Modified
- `app/core/config.py` — Added `public_knowledge_base_dir` setting (default `knowledge_base/public`) and `resolved_public_kb_dir()` helper.
- `.env.example` — Documented `PUBLIC_KNOWLEDGE_BASE_DIR=knowledge_base/public`.
- `app/backend/main.py` — Registered `retrieval_router` on the FastAPI application.
- `README.md` — Updated implementation status and documentation links.

No Phase 2 policy files in `knowledge_base/` were modified. No `LICENSE` file was created.

---

## 3. How the Retrieval Algorithm Works (Beginner-Friendly Explanation)

Instead of using machine-learning embeddings or a vector database, the retrieval engine uses a transparent, step-by-step keyword scoring method:

1. **Clean the Words:** Both the student's question and each policy section are converted to lowercase, split into words/numbers, stripped of common filler words (`the`, `is`, `what`, `how`), and lightly stemmed so `absences` matches `absence` and `refunds` matches `refund`.
2. **Measure Word Rarity (IDF):** Words that appear in almost every policy (like `student` or `northfield`) receive a low weight, while specific words (like `tardy`, `installment`, `bereavement`, or `refund`) receive a much higher weight.
3. **Prioritize Titles and Headings:** A keyword match inside a section heading counts **3x** as much as a match in the body text, and a match in the document title counts **2.5x** as much. Exact two-word phrases (like `"late penalty"` or `"minimum attendance"`) earn a small bonus.
4. **Convert to a 0–1 Score & Filter Noise:** Each section gets a deterministic score between `0.0` and `1.0`. If no section passes the minimum relevance threshold—or if a query only accidentally matched one generic word—the engine returns `found: false` instead of forcing an unrelated policy into the results.
5. **Resolve Competing Policy Versions:** If a matched policy has multiple versions (like `POL-REF-005` Old Refund Policy and `POL-REF-006` Current Refund Policy), the engine checks `Effective Date`, `Approval Date`, and `Status` against the reference date. Current questions get the active current policy; historical questions (like *"old 2023 refund policy"*) can still access the superseded version; and ambiguous or future-dated-only cases return `ambiguous_policy` so a human can review them.

---

## 4. Actual Test Results

Command executed:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

Result: **34 passed, 0 failed** (1 Starlette/httpx deprecation warning from FastAPI's `TestClient` import):
- `tests/test_foundation.py` (Phase 1 regression): **4 / 4 passed**
- `tests/test_knowledge_base.py` (Phase 2 regression): **6 / 6 passed**
- `tests/test_retrieval.py` (Phase 3 new suite): **24 / 24 passed**

---

## 5. Assumptions About Phase 2 Documents

Because the Phase 2 documents are provisional and awaiting final user review, the loader and conflict resolver were built to adapt cleanly to the existing format:
- **Metadata Header Format:** Assumes `- **Field Name:** value` bullet lines above `---`, matching all 10 existing public policy documents.
- **Container Headings:** Assumes top-level `## X.0` headings with no direct body text act as parent groupings for `### X.Y` subsections; their titles are preserved as `parent_heading` on child sections rather than returned as empty passages.
- **Policy Family Linking:** Groups competing versions using both explicit `Supersedes` / `Superseded By` IDs and normalized base titles so future revisions work even if a draft omits a supersession link.
- **No Content Rewrites:** All 10 provisional Phase 2 files and the restricted contact sheet were left completely untouched.

---

## 6. Known Issues and Limitations

- **Synonym Gaps:** Pure keyword matching does not automatically map unrelated synonyms (e.g., `"flunk"` vs. `"fail"`).
- **Provisional Knowledge Base:** Policy rules and dates remain provisional until the user completes Phase 2 review.
- **Indirect Prompt Injection Fixture:** `assessment_policy.md` Section `3.2` intentionally contains a security-testing payload; neutralizing indirect prompt injection is scheduled for the security and Gemini integration phases.
- **Test Warning:** FastAPI's `TestClient` emits a benign `StarletteDeprecationWarning` regarding `httpx` in the current dependency version.

---

## 7. Remaining Work for Later Phases

- **Phase 4+:** Google Gemini API service layer (`gemini-3.8-flash` availability check and integration), context assembly and token-budget trimming, session conversation history.
- **Security Hardening:** Four-layer prompt-injection defense, structured Option A JSON output validation, and minimal audit logging.
- **Frontend & Evaluation:** Full interactive Streamlit chat UI (citations, confidence, escalation indicators), 30-case Baseline vs. Hardened evaluation suite, comparison report, genuine screenshots, and one-page PDF report.
