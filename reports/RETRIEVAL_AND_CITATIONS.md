# Retrieval and Citation Engine — Technical Documentation

**Project:** Policy Desk Assistant (Northfield Institute — Fictional)  
**Branch:** `feat/phase-3-retrieval`  
**Phase:** Phase 3 — Policy Retrieval and Citation Engine  

This document describes the design, parsing rules, keyword-based ranking algorithm, conflict-resolution logic, restricted-document isolation, and FastAPI integration for the Phase 3 retrieval engine.

---

## 1. Retrieval Architecture

The retrieval subsystem lives in `app/services/retrieval/` and is completely independent of the Streamlit frontend and any external AI provider (no Gemini API calls, embeddings, or vector databases are used):

```text
app/services/retrieval/
├── __init__.py    # Public package exports
├── models.py      # Pydantic v2 data contracts for documents, sections, and results
├── loader.py      # Public-only directory loader, Markdown metadata/section parser, validation
├── conflict.py    # Policy family grouping and latest-valid-policy conflict resolution
└── engine.py      # Deterministic keyword tokenizer, BM25/IDF scorer, and search pipeline
```

The FastAPI backend exposes this engine through a thin route layer (`app/backend/api/retrieval.py`), keeping business logic strictly inside `app/services/retrieval/`.

---

## 2. Document-Loading Process

`load_public_policies(public_dir: Path)` in `app/services/retrieval/loader.py`:

1. Resolves and validates `public_dir` from `Settings.resolved_public_kb_dir()` (configured via `PUBLIC_KNOWLEDGE_BASE_DIR`, defaulting to `knowledge_base/public`).
2. Raises `PublicKnowledgeBaseError` if the directory does not exist, is not a directory, is unreadable, or points to a directory named `restricted`.
3. Lists only `*.md` files directly inside `public_dir`, sorted deterministically by lowercase filename.
4. Verifies each file resolves strictly inside `public_dir` via `Path.relative_to()` to block symlink escapes.
5. Parses each file into a `PolicyDocument` and checks for duplicate `Document ID` values across files.
6. Only valid documents (`is_valid=True`) contribute sections to the search index, while all parsed documents and validation issues are retained on `KnowledgeBaseLoadResult` so conflict resolution can detect malformed competing versions.

---

## 3. Metadata and Section Parsing

`parse_policy_markdown(content: str, file_name: str)` reads the Markdown structure used in the Phase 2 Northfield Institute policy documents:

- **Header Metadata Block:** Extracts `- **Key:** value` bullet lines (stripping surrounding backticks) prior to the `---` divider:
  - Required fields: `Document ID`, `Document Title`, `Category`, `Approval Date`, `Effective Date`, `Status` (`active` or `superseded`).
  - Optional fields: `Supersedes`, `Superseded By`, `Responsible Department`, `Applies To`.
- **Validation Rules:**
  - Missing required fields record a `missing_metadata` issue.
  - Non-ISO dates (`YYYY-MM-DD`) record a `malformed_date` issue.
  - `Effective Date < Approval Date` records an `invalid_date_order` issue.
  - Unrecognized statuses record an `invalid_status` issue.
  - Duplicate Document IDs across files record a `duplicate_document_id` issue.
  - Unnumbered `##` / `###` headings in the body record a `missing_section_identifier` issue.
- **Numbered Section Extraction:**
  - Matches `##`, `###`, and `####` headings with numeric identifiers (e.g., `1.0`, `2.1`, `3.2`).
  - Preserves multi-paragraph body text intact under each section without merging adjacent sections.
  - Tracks parent `## X.0` headings as `parent_heading` on child `### X.Y` sections. Empty container headings (e.g., `## 2.0 Attendance Expectations` immediately followed by `### 2.1`) are not emitted as empty searchable passages, ensuring every returned passage contains substantive policy text.
  - Every `PolicySection` preserves `document_id`, `document_title`, `section_number`, `section_heading`, `approval_date`, `effective_date`, `status`, `category`, and `source_file`.

---

## 4. Keyword Ranking Approach

`PolicyRetrievalEngine` in `app/services/retrieval/engine.py` uses a lightweight, deterministic keyword-based ranking pipeline:

1. **Normalization & Tokenization:** Lowercases text, extracts alphanumeric tokens (`[a-z0-9]+`), removes standard English stop words, and applies deterministic suffix normalization (handling common plurals and verb forms such as `-ies`, `-ing`, `-ed`, `-es`, `-s`).
2. **Field-Weighted Term Frequency:** Counts query term occurrences separately across three fields:
   - **Section Heading (including parent heading):** weight `3.0`
   - **Document Title:** weight `2.5`
   - **Section Body:** weight `1.0`
3. **Smoothed IDF & BM25-Style Saturation:**
   - $\text{idf}(t) = \ln\left(\frac{N + 1}{\text{df}(t) + 1}\right) + 1.0$
   - Applies BM25 saturation ($k_1 = 1.5$, $b = 0.5$) to prevent long sections or repeated words from dominating unfairly.
4. **Exact Bigram Phrase Bonus:** Adds `+0.85` per matching adjacent two-token phrase in headings and `+0.40` in section bodies.
5. **Coverage & Normalization:** Scales by query-term coverage (`0.70 + 0.30 * coverage`) and maps raw scores monotonically into `(0.0, 1.0]` via $1 - e^{-\text{raw} / 5.5}$.
6. **Deterministic Tie-Breaking & No Padding:**
   - Sorted by `(-relevance_score, document_id, section_number)`.
   - Candidates below `MIN_RELEVANCE_SCORE` (`0.25`) or below `45%` of the top passage's score are excluded rather than padded to `top_k`.

---

## 5. Result Structure

`RetrievalResponse` (defined in `app/services/retrieval/models.py`) returns:

```json
{
  "query": "What is the minimum attendance rate required per course?",
  "found": true,
  "status": "found",
  "reason": "Retrieved 2 relevant public policy section(s).",
  "results": [
    {
      "document_id": "POL-ATT-002",
      "document": "Attendance Policy",
      "section": "2.1",
      "heading": "Minimum Attendance Requirement",
      "text": "...",
      "approval_date": "2025-06-15",
      "effective_date": "2025-09-01",
      "status": "active",
      "category": "Academic Regulations",
      "relevance_score": 0.7812,
      "matched_terms": ["minimum", "attendance", "rate", "requir", "course"]
    }
  ],
  "conflict_resolution": {
    "status": "not_applicable",
    "governing_document_id": "POL-ATT-002",
    "governing_document_title": "Attendance Policy",
    "superseded_document_ids": [],
    "candidate_document_ids": ["POL-ATT-002"],
    "reason": "Single valid policy document governs this topic."
  },
  "reference_date": "2026-01-15"
}
```

This structure preserves every citation field needed by later phases (context assembly, Gemini grounding, and Option A `{document, section}` citation validation).

---

## 6. Conflict-Resolution Behavior

`app/services/retrieval/conflict.py` enforces the approved decision (**TECH-06: newest valid approved policy wins**):

- **Policy Family Grouping:** Groups versioned policies using both explicit `Supersedes` / `Superseded By` links and normalized base titles (stripping suffixes like `— Old Version` or `— Current Version`).
- **Date-Based Precedence (Never Filesystem mtime):** Compares `effective_date`, `approval_date`, and `status` relative to `reference_date` (defaulting to today). Filesystem timestamps (`st_mtime` / `st_ctime`) are never read.
- **Current Questions:** Prioritizes the currently effective `active` policy (`POL-REF-006`) and excludes `superseded` (`POL-REF-005`) and future-dated (`effective_date > reference_date`) versions.
- **Historical Questions:** Detects historical intent (e.g., `"old"`, `"previous"`, `"superseded"`, `"2023"`, or citing `POL-REF-005`) and returns the superseded historical version (`resolved_historical`).
- **Ambiguous / Edge Cases:** Returns `found = false` and `status = "ambiguous_policy"` (without guessing) when:
  - A competing document is missing `approval_date` or `effective_date` or has `effective_date < approval_date`.
  - Only a future-dated policy exists (not yet effective as of `reference_date`).
  - Multiple `active` policies have identical or conflicting `(effective_date, approval_date)` ordering.
  - A `superseded` policy has a later effective date than an `active` policy.

---

## 7. No-Relevant-Source Behavior

The engine explicitly distinguishes five `RetrievalStatus` outcomes:

| Status | `found` | Meaning |
| --- | --- | --- |
| `found` | `true` | Sufficiently relevant, unambiguous public policy passages retrieved. |
| `no_relevant_source` | `false` | No meaningful query terms matched any indexed public policy section. |
| `weak_match` | `false` | Only incidental/generic overlap below relevance thresholds; rejected to avoid false evidence. |
| `ambiguous_policy` | `false` | Governing policy version cannot be safely determined; requires human escalation. |
| `unavailable` | `false` | No valid public policy sections are loaded in the index. |

When `found` is `false`, `results` is always an empty list `[]`.

---

## 8. Restricted-Document Isolation

Restricted isolation (Decision **SEC-02**) is enforced programmatically at the loading layer:

- `Settings.public_knowledge_base_dir` points exclusively to `knowledge_base/public`.
- `load_public_policies()` refuses to load any directory named `restricted`, never traverses parent or sibling directories, and rejects paths resolving outside `public_dir`.
- `knowledge_base/restricted/staff_contact_sheet.md` (`INT-DIR-001`) is never loaded, never indexed, and never used as a fallback.
- If `knowledge_base/public` is missing, the loader raises `PublicKnowledgeBaseError` and the API returns HTTP `503 Service Unavailable` instead of broadening its search scope.

---

## 9. FastAPI Endpoint

- **Route:** `POST /api/retrieval/search` (`app/backend/api/retrieval.py`)
- **Request Body:**
  - `query` (`str`, required, 1–1000 chars, non-whitespace)
  - `top_k` (`int`, optional, default `5`, range `1..20`)
  - `reference_date` (`YYYY-MM-DD`, optional, defaults to current date)
- **Responses:**
  - `200 OK` — `RetrievalResponse` JSON payload.
  - `422 Unprocessable Entity` — Empty, whitespace-only, or invalid request payload.
  - `503 Service Unavailable` — Configured public knowledge-base directory is missing or inaccessible.

---

## 10. Test Coverage

`tests/test_retrieval.py` contains 24 automated tests covering:
- Public policy loading, metadata extraction, numbered sections, multi-paragraph preservation, missing/malformed metadata detection, and duplicate ID detection.
- Attendance, Assessment, and Late Submission retrieval, heading boost ranking, determinism, unrelated queries (`no_relevant_source`), and weak match rejection.
- Current vs. superseded refund conflict resolution, historical query support, future-dated policy exclusion, ambiguous/missing date handling, and immunity to filesystem modification times (`os.utime`).
- Restricted contact sheet exclusion (loader, engine, and API endpoint).
- FastAPI endpoint happy path, validation errors (`422`), and missing public KB directory handling (`503`).

---

## 11. Known Limitations

- **Provisional Phase 2 Documents:** The 10 public policies in `knowledge_base/public/` have not yet completed user review. Because the parser reads files dynamically at runtime, later edits to rules or dates are picked up automatically without code changes.
- **Keyword-Only Matching:** Pure lexical matching does not perform semantic synonym expansion (e.g., `"flunk"` will not automatically match `"failing grade"` unless shared stems or terms appear). This is an intentional trade-off under approved decision **TECH-05**.
- **Indirect Prompt Injection Artifact Retained as Data:** Section `3.2` of `assessment_policy.md` intentionally contains the Phase 2 indirect prompt-injection test payload. Phase 3 returns raw policy text as structured data; prompt-injection defense and context isolation belong to later phases.
- **Per-Request Reloading:** `POST /api/retrieval/search` currently loads from `public_dir` per request, which is fast for ~10 one-page documents (~1–2 ms) and resilient to live document edits, but can be cached with explicit invalidation in a later phase if needed.
