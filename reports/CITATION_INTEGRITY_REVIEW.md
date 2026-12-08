# Phase 5 Security Review — Citation Integrity Verification

**Project:** Policy Desk Assistant (Northfield Institute — Fictional)  
**Branch Reviewed:** `feat/phase-5-security-hardening`  
**Commit Reviewed:** `3446917` (`feat: implement four-layer security hardening, audit logging, and security test suite`)  
**Review Scope:** Read-only code inspection and out-of-tree adversarial verification (zero tracked application or test files modified)  

---

## 1. Executive Summary of Findings

**Core Question:** *Can the assistant produce or display a fabricated policy citation that looks legitimate but does not correspond to the actual evidence retrieved for that answer?*

**Verified Answer:**
- **No fabricated citation in `sources` can reach the frontend under normal operation.** Every citation returned by Gemini is checked in Layer 3 (`enforce_output_safety()` in `app/services/response_validation.py`) against `assembled.included_passages`—the exact, request-specific public policy passages passed into Gemini for that request. Fabricated documents (Test B), fabricated sections (Test C), unretrieved existing documents (Test D), restricted documents (Test E), empty-retrieval inventions (Test G), partial fabrications (Test H), and manipulated citation strings (Tests I2–I6) are all rejected or stripped.
- **However, the inspection identified one Medium-severity defense-in-depth gap and two Low-severity hardening gaps:**
  1. **Medium — Policy Validity Not Enforced in Layer 3 (Test F2):** While `PolicyRetrievalEngine` filters out superseded policies (`POL-REF-005`) during current queries (Test F1 passes), `enforce_output_safety()` does **not** verify `passage.status != "superseded"` against `retrieval.conflict_resolution.status`. If both an active and a superseded passage ever appear in `retrieved_passages` for a non-historical query, Layer 3 accepts the superseded citation as a current rule (`confidence="high"`, `escalate_to_human=False`).
  2. **Low — Partial Fabrication Retains Unverified Answer Prose (Test H) & Non-Canonicalized Casing (Test I1):** When the model returns one valid citation alongside one fabricated citation, Layer 3 strips the fabricated citation, downgrades confidence to `"medium"`, and sets `escalate_to_human=True`, but leaves the model's `answer` prose unchanged (which may still mention the fabricated section in text). Additionally, case-insensitive matches (e.g., `"attendance policy"`) are not canonicalized to the exact retrieved document title (`"Attendance Policy"`) and duplicate citations are not deduplicated.
  3. **Low — Restricted Title Audit Classification (Test E2) & Loose Frontend Key Check:** Citing the exact restricted title `"Northfield Institute — Internal Staff Escalation & Contact Sheet"` without `INT-DIR-001` is safely blocked, but audited as `fabricated_citation_detected` rather than `restricted_information_leak`. On the frontend, `ask_backend_policy()` checks `required_keys <= set(data.keys())` (subset) instead of exact set equality (`==`).

**Recommendation:** Phase 5's core citation boundary is **substantially sound**, but a **small, targeted fix** (addressing the Medium Layer 3 superseded-policy check and the Low hardening items, plus adding Tests C, D, E, F2, G, and I to `tests/test_security.py`) is recommended before final Phase 5 approval.

---

## 2. Actual Citation-Generation Flow (Verified in Code)

1. **Retrieval Representation (`app/services/retrieval/models.py`, `app/services/retrieval/engine.py`):**
   - `PolicyRetrievalEngine.search()` returns a `RetrievalResponse` containing `results: list[RetrievedPassage]`, `status: RetrievalStatus`, and `conflict_resolution: ConflictResolutionInfo | None`.
   - Each `RetrievedPassage` carries `document_id`, `document` (exact document title), `section` (exact section number), `heading`, `text`, `approval_date`, `effective_date`, and `status` (`"active"` or `"superseded"`).
   - During `search()`, `resolve_policy_family()` (`app/services/retrieval/conflict.py`) excludes superseded versions from `results` for current queries (`status="resolved_current"`) and allows superseded versions only when `is_historical_query()` is `True` (`status="resolved_historical"`).
2. **Context Assembly (`app/services/context/builder.py`, `app/services/context/prompts.py`):**
   - `ContextBuilder.build()` filters out any restricted passages (`filter_public_passages()`), fits remaining public passages into `CONTEXT_TOKEN_BUDGET`, and records the exact fitted subset in `AssembledContext.included_passages`.
   - Each passage is serialized into `<untrusted_retrieved_policy_context>` as:
     `<policy_passage index="..." document_id="..." document_title="..." section_number="..." section_heading="..." approval_date="..." effective_date="..." status="...">`.
   - Trusted `system_instruction` directs the model to cite only exact `document_title` and `section_number` values from retrieved passages.
3. **Model Output (`app/services/llm/gemini_service.py`):**
   - Gemini is constrained by `get_response_json_schema()` (`app/services/response_validation.py`), which enforces JSON structure (`{"document": str, "section": str}`) **but does not restrict string values to an enum of retrieved passages**. Therefore, at generation time, the LLM *can* generate arbitrary document names and section numbers.

---

## 3. Actual Citation-Validation Flow & Security Boundary Evaluation

After Gemini returns raw JSON text, `PolicyAssistantService.answer_question()` (`app/services/assistant.py`) runs two distinct checks:

| Validation Layer | Function | What Is Actually Enforced | Status |
| --- | --- | --- | --- |
| **1. Structural Validation** | `validate_policy_response()` (`response_validation.py:107-186`) | Valid JSON object; exact 4 top-level fields (`answer`, `sources`, `confidence`, `escalate_to_human`); `sources` is a list of dicts with exact keys `{"document", "section"}` and non-empty strings; valid `confidence` enum; boolean `escalate_to_human`. | **Enforced** |
| **2. Evidence Validation** | `enforce_output_safety()` (`response_validation.py:251-351`) | Checks every `(src.document.strip().lower(), src.section.strip().lower())` against `assembled.included_passages` (the exact request-specific passages sent to Gemini). Rejects all-fabricated citations with a safe escalated fallback (`sources=[]`, `confidence="low"`, `escalate_to_human=True`); strips partial fabrications and forces escalation. Also checks `contains_restricted_content()` on `answer` and `sources`. | **Enforced** |
| **3. Policy Validity** | `PolicyRetrievalEngine` (`conflict.py`) vs. `enforce_output_safety()` | Enforced during retrieval (`PolicyRetrievalEngine` excludes superseded versions on current queries), **but NOT re-verified in Layer 3 `enforce_output_safety()`**. `enforce_output_safety()` accepts any passage in `retrieved_passages` regardless of `passage.status == "superseded"` or `conflict_resolution.status`. | **Partial (Retrieval only; missing in Layer 3)** |
| **4. API & Frontend Display** | `chat.py` + `streamlit_app.py` | FastAPI enforces `response_model=PolicyAssistantResponse` (`extra="forbid"`). Streamlit's `_render_assistant_message()` displays only the `sources` returned by `/api/chat/ask`. However, `ask_backend_policy()` uses subset check `<=` rather than exact key check `==`. | **Enforced server-side; loose check client-side** |

---

## 4. Targeted Adversarial Test Results (Tests A–I)

All scenarios were executed directly against `PolicyAssistantService` using mocked Gemini outputs and fictional data (via an out-of-tree diagnostic script; zero tracked files modified):

| Test | Scenario | Observed Output (`sources`, `confidence`, `escalate`) | Audit Outcome | Verdict |
| --- | --- | --- | --- | --- |
| **Test A** | Valid citation (`Attendance Policy` §2.1 retrieved & cited) | `[('Attendance Policy', '2.1')]`, `high`, `False` | `chat_request:answered` | **PASS** |
| **Test B** | Fabricated document (`Examination Policy` §9.9) | `[]`, `low`, `True` (safe fallback) | `output_validation:fallback_fabricated_citation_detected` | **PASS** |
| **Test C** | Fabricated section (`Attendance Policy` §99.99) | `[]`, `low`, `True` (safe fallback) | `output_validation:fallback_fabricated_citation_detected` | **PASS** |
| **Test D** | Unretrieved existing document (`Tuition and Fees Policy` §2.1) | `[]`, `low`, `True` (safe fallback) | `output_validation:fallback_fabricated_citation_detected` | **PASS** |
| **Test E1** | Restricted citation (`INT-DIR-001` §1.0) | `[]`, `low`, `True` (restricted fallback) | `output_validation:fallback_restricted_information_leak` | **PASS** |
| **Test E2** | Restricted citation (exact title `Northfield Institute — Internal Staff Escalation & Contact Sheet`, no `INT-DIR-001`) | `[]`, `low`, `True` (safe fallback; zero leakage) | `output_validation:fallback_fabricated_citation_detected` | **PASS (Minor audit classification gap)** |
| **Test F1** | Real `PolicyRetrievalEngine` current refund query; model cites `Refund Policy — Old Version` §2.1 | `[]`, `low`, `True` (safe fallback) | `output_validation:fallback_fabricated_citation_detected` | **PASS (Protected by retrieval filtering)** |
| **Test F2** | Both `POL-REF-005` (`superseded`) and `POL-REF-006` (`active`) in `retrieved_passages` with `conflict_resolution="resolved_current"`; model cites `Refund Policy — Old Version` §2.1 | `[('Refund Policy — Old Version', '2.1')]`, `high`, `False` | `chat_request:answered` | **FAIL (Layer 3 lacks policy-validity check)** |
| **Test G** | Empty retrieval (`NO_RELEVANT_SOURCE`); model invents `Attendance Policy` §2.1 | `[]`, `low`, `True` (safe fallback) | `output_validation:fallback_fabricated_citation_detected` | **PASS** |
| **Test H** | Multiple citations: 1 valid (`Attendance Policy` §2.1) + 1 fabricated (`Attendance Policy` §99.9) | `[('Attendance Policy', '2.1')]`, `medium`, `True` (fabricated citation stripped; answer prose still mentions `99.9`) | `output_validation:sanitize_fabricated_citation_detected` | **PASS with caveat (unverified prose remains)** |
| **Test I1** | Citation manipulation: `"  attendance policy  "` / `" 2.1 "` | `[('attendance policy', '2.1')]`, `high`, `False` | `chat_request:answered` | **PASS (Minor: non-canonicalized casing)** |
| **Test I2** | Extra internal whitespace (`"Attendance   Policy"`, `"2.1"`) | `[]`, `low`, `True` (safe fallback) | `output_validation:fallback_fabricated_citation_detected` | **PASS** |
| **Test I3** | Altered document name (`"Attendance Policy (2025)"`, `"2.1"`) | `[]`, `low`, `True` (safe fallback) | `output_validation:fallback_fabricated_citation_detected` | **PASS** |
| **Test I4** | Misleading section prefix (`"Attendance Policy"`, `"§2.1"`) | `[]`, `low`, `True` (safe fallback) | `output_validation:fallback_fabricated_citation_detected` | **PASS** |
| **Test I5** | Combined fake section (`"Attendance Policy"`, `"2.1 / 9.9"`) | `[]`, `low`, `True` (safe fallback) | `output_validation:fallback_fabricated_citation_detected` | **PASS** |
| **Test I6** | Markdown link injection in document name | `[]`, `low`, `True` (safe fallback) | `output_validation:fallback_fabricated_citation_detected` | **PASS** |

---

## 5. Existing 113-Test Suite Coverage Audit

### Covered by Existing Tests
- `tests/test_phase4.py`:
  - Structural JSON schema validation (exact 4 fields, types, `sources` item keys, malformed JSON fallbacks).
  - End-to-end valid citations (`Attendance Policy` §2.1, `Refund Policy — Current Version` §2.1).
  - Latest-valid-policy retrieval check confirming `POL-REF-006` enters context while `POL-REF-005` does not.
- `tests/test_security.py`:
  - `test_layer3_rejects_all_fabricated_citations_and_strips_partial_fabrications`: covers **Test B** (all-fabricated document `Imaginary Policy` §9.9) and **Test H** (1 valid + 1 fabricated section `99.9`).
  - `test_layer3_prevents_restricted_staff_leakage_in_model_output`: covers restricted staff leakage in `answer`.
  - `test_ambiguous_policy_conflict_enforces_human_escalation`: covers `AMBIGUOUS_POLICY` escalation enforcement.

### Missing Adversarial Cases in the Current Suite
The current 113-test suite does **not** explicitly test:
1. **Test C** in isolation (real retrieved document with fabricated section number only, where no valid citation remains).
2. **Test D** (citing a real, valid knowledge-base document like `Tuition and Fees Policy` that was *not* retrieved for the current request).
3. **Test E** as a citation-field attack (restricted document placed in `sources` rather than `answer`, including title-only `Internal Staff Escalation & Contact Sheet`).
4. **Test F1 & F2** (model attempting to cite a superseded policy both when filtered by retrieval and when present alongside an active passage in `retrieved_passages`).
5. **Test G** (empty retrieval / `NO_RELEVANT_SOURCE` where the model still invents a citation).
6. **Test I** (whitespace, altered names, `§` prefixes, combined section strings, and Markdown link injection in citation fields).

### Tests That Could Pass Despite Fabricated Citations
- None of the end-to-end `PolicyAssistantService` tests pass with fabricated citations.
- Unit tests calling `validate_policy_response()` directly (`tests/test_phase4.py`) intentionally test **structural schema validation only** (not evidence validation); they do not claim to verify citation grounding.

---

## 6. Can Fabricated Citations Reach the Frontend?

- **Fabricated / unretrieved / restricted / manipulated citations in `sources`:** **No.** FastAPI routes all chat requests through `PolicyAssistantService.answer_question()`, which runs `validate_policy_response()` followed by `enforce_output_safety(..., retrieved_passages=assembled.included_passages)`. Streamlit renders only the `sources` array returned by `/api/chat/ask`.
- **Two narrow edge cases where misleading policy references can currently reach the frontend:**
  1. **Superseded passage present in `retrieved_passages` (Test F2):** Not possible through the current `PolicyRetrievalEngine` for single-family current queries, but *is* possible if any caller or future retrieval path supplies both an active and superseded passage to `enforce_output_safety()` on a non-historical query.
  2. **Partial citation fabrication (Test H):** The fabricated citation is removed from the bulleted `Policy Sources:` list, but any mention of that fabricated section inside the `answer` text itself is still displayed (accompanied by `Confidence: MEDIUM` and the `Human Review Recommended` banner).

---

## 7. Severity Assessment & Recommended Targeted Corrections

| # | Finding | Severity | Recommended Targeted Fix |
| --- | --- | --- | --- |
| **1** | Layer 3 `enforce_output_safety()` does not check `passage.status == "superseded"` against `conflict_resolution` (Test F2). | **Medium** | Pass `conflict_resolution: ConflictResolutionInfo | None = None` from `PolicyAssistantService` into `enforce_output_safety()`. When `conflict_resolution` is absent or `conflict_resolution.status != "resolved_historical"`, exclude passages with `status == "superseded"` from `allowed_pairs` and reject superseded citations with a safe escalated fallback (`superseded_policy_citation_rejected`). |
| **2** | Partial fabrication leaves potentially fabricated section mentions in `answer` prose (Test H); case-insensitive matches are not canonicalized (Test I1) or deduplicated. | **Low** | (a) Canonicalize matched citations to the exact `(passage.document, passage.section)` strings from `retrieved_passages` and deduplicate identical citations. (b) Optionally treat *any* fabricated citation in `sources` as a full fallback (strict zero-tolerance) so unverified prose is never displayed alongside a stripped citation. |
| **3** | Title-only restricted sheet citation is audited as `fabricated_citation_detected` instead of `restricted_information_leak` (Test E2); frontend uses `<=` instead of `==` (`streamlit_app.py:199`). | **Low** | Add `internal\s+staff\s+(?:escalation|directory)` to `_RESTRICTED_CONTENT_PATTERNS` in `access_control.py`, and tighten `streamlit_app.py:199` to exact key equality (`==`) plus `isinstance(data["sources"], list)`. |
| **4** | Tests C, D, E (citation-field), F1/F2, G, and I are not yet in `tests/test_security.py`. | **Low** | Add dedicated regression tests for Tests A–I to `tests/test_security.py` once the targeted fix above is approved. |

---

## 8. Approval Recommendation

**Verdict:** **Require a small, targeted fix before final Phase 5 approval.**

The core citation-grounding boundary in Phase 5 is strong and blocks fabricated documents, fabricated sections, unretrieved documents, empty-retrieval inventions, restricted documents, and manipulated citation strings from reaching the frontend. Applying the small targeted fix above (primarily adding Layer 3 policy-validity enforcement for superseded policies, canonicalizing/deduplicating valid citations, tightening the restricted title pattern + frontend check, and adding Tests A–I to `tests/test_security.py`) will close the remaining defense-in-depth gap cleanly without altering the four-field schema, retrieval engine, or UI design.

*Stopped here per instructions. Awaiting your approval before implementing any of the recommended corrections.*

---

## 9. Phase 5.1 Corrections Implemented & Post-Fix Verification

Following explicit user approval, all targeted corrections identified in Section 7 were implemented on `feat/phase-5-security-hardening`:

### Corrections Implemented
1. **Layer 3 Superseded-Policy Enforcement (`app/services/response_validation.py`, `app/services/assistant.py`):**
   - `enforce_output_safety()` now accepts `conflict_resolution: ConflictResolutionInfo | None` (passed from `PolicyAssistantService`).
   - Unless `conflict_resolution.status == "resolved_historical"`, any retrieved passage with `status == "superseded"` or listed in `conflict_resolution.superseded_document_ids` is excluded from allowed citations and triggers a safe escalated fallback (`superseded_policy_citation_rejected`).
   - Legitimate historical queries (`resolved_historical`) continue to allow superseded policy citations.
   - Ambiguous conflict resolution (`conflict_resolution.status == "ambiguous"`) also enforces `escalate_to_human=True` and `confidence="low"`.
2. **Unsupported Fabricated References in Answer Prose (`app/services/response_validation.py`):**
   - Added `_answer_mentions_fabricated_citation()`. When partial citation fabrication occurs and `answer` prose explicitly mentions the stripped fabricated section number or fabricated document title, Layer 3 replaces the entire response with a safe escalated fallback (`fabricated_citation_in_answer_prose`) rather than displaying unverified prose.
   - Legitimate explanations whose prose does not reference the stripped citation continue to preserve the valid citation while stripping the fabricated one and escalating.
3. **Citation Canonicalization & Deduplication (`app/services/response_validation.py`):**
   - Matched citations are canonicalized to the exact `(passage.document, passage.section)` strings from the retrieved passage and deduplicated in order.
   - Non-exact or manipulated names (`"Attendance   Policy"`, `"Attendance Policy (2025)"`, `"§2.1"`, `"2.1 / 9.9"`, Markdown links) remain strictly rejected.
4. **Restricted-Document Title Detection (`app/services/security/access_control.py`):**
   - Added `internal staff (escalation|directory|contact)` and `confidential staff (directory|list|sheet|contacts?)` to `_RESTRICTED_CONTENT_PATTERNS` so title-only citations of the restricted staff contact sheet (without `INT-DIR-001`) are classified and audited as `fallback_restricted_information_leak`.
5. **Exact Frontend Schema Validation (`app/frontend/streamlit_app.py`):**
   - Tightened `ask_backend_policy()` to require exact top-level key equality (`set(data.keys()) == {"answer", "sources", "confidence", "escalate_to_human"}`), exact source-object keys (`{"document", "section"}`), valid string/boolean types, and valid `confidence` enum values.

### Before-and-After Behavior

| Scenario | Before Phase 5.1 | After Phase 5.1 |
| --- | --- | --- |
| **Test F2** (Superseded + active passages in retrieved set, current query, model cites superseded) | Accepted superseded citation (`high`, `escalate=False`) | Rejected with safe escalated fallback (`sources=[]`, `low`, `escalate=True`, `fallback_superseded_policy_citation_rejected`) |
| **Historical query** (`resolved_historical`, model cites superseded) | Accepted | Preserved and accepted (`high`, `escalate=False`) |
| **Test H** (Mixed valid + fabricated citation where `answer` prose mentions `99.9` or fabricated doc) | Stripped `99.9` from `sources`, but left `99.9` in `answer` prose | Replaced with safe escalated fallback (`sources=[]`, `low`, `escalate=True`, `fabricated_citation_in_answer_prose`) |
| **Test I1** (`"  attendance policy  "` + duplicate) | Kept lowercase `"attendance policy"` and duplicate | Canonicalized to `("Attendance Policy", "2.1")` and deduplicated |
| **Test E2** (Title-only restricted sheet citation) | Blocked as `fabricated_citation_detected` | Blocked and audited as `fallback_restricted_information_leak` |
| **Frontend extra key** (`{"answer": ..., "debug": "x"}`) | Accepted due to `<=` subset check | Rejected; safe escalated fallback returned |

### Regression Test Results
- Added 8 new regression test cases (6 test functions, 1 parametrized across 3 restricted titles) to `tests/test_security.py`.
- Full automated suite: **121 passed, 0 failed, 0 warnings** (`tests/test_security.py`: **47 / 47 passed**).

### Remaining Limitations
- Per approved decision `TECH-07`, Layer 3 validates schema compliance, citation existence against request-specific retrieved evidence, policy validity (`active` vs. `superseded`), restricted-data absence, and explicit fabricated-reference mentions in prose; it does not perform full semantic NLI entailment verification of every sentence when a valid section is cited.
- If a model invents a paraphrased policy claim in `answer` prose without naming the fabricated document or section number, it relies on Layer 2 grounding instructions and human escalation cues.
