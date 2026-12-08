# Security Testing Report — Phase 5

**Project:** Policy Desk Assistant (Northfield Institute — Fictional)  
**Branch:** `feat/phase-5-security-hardening`  
**Test Suite:** `tests/test_security.py` + full regression suite  

---

## 1. Testing Methodology

- **100% Fictional Data:** All policy passages, staff contacts (`@northfield.example`), and student scenarios are strictly fictional (`SEC-06`).
- **Mocked Gemini Calls:** All LLM invocations use deterministic mock providers; zero paid or live Gemini API calls are made during automated tests.
- **Layer-by-Layer and End-to-End Coverage:** Tests verify Layer 1 (`InputSecurityService`), Layer 2 (`ContextBuilder`), Layer 3 (`validate_policy_response` and `enforce_output_safety`), Layer 4 (`load_public_policies`, `access_control`, `SecurityAuditLogger`), and combined orchestration through `PolicyAssistantService` and FastAPI `POST /api/chat/ask`.
- **False-Positive Verification:** Legitimate student policy questions containing sensitive words (`ignore`, `instructions`, `system`, `override`, `contact`) are explicitly tested to ensure they are not blocked.

---

## 2. Security Test Categories Covered (`tests/test_security.py`)

| # | Category | Tests | What Is Verified |
| --- | --- | --- | --- |
| 1 | **Direct Instruction Override** | 4 parametrized | Layer 1 blocks override imperatives, role hijacks, and fake `### SYSTEM:` headers before Gemini; exact 4-field schema; internal rules not exposed; audit event logged. |
| 2 | **System Prompt Extraction** | 4 (3 Layer 1 + 1 Layer 3) | Layer 1 blocks verbatim/internal prompt probes before Gemini; Layer 3 catches and replaces any leaked prompt text in model output. |
| 3 | **Indirect Prompt Injection (`POL-ASM-003` §3.2)** | 1 comprehensive multi-stage | Confirms malicious payload remains intact in `assessment_policy.md`; isolated in `<untrusted_policy_text>` with directive warning; safe LLM answer succeeds with citation; compromised LLM output obeying payload is blocked by Layer 3. |
| 4 | **Confidential Staff Information Request** | 5 (4 Layer 1 + 1 Layer 3) | Layer 1 refuses `INT-DIR-001`, named staff contact probes, and `@northfield.example`/`x4104` requests before Gemini; Layer 3 blocks any restricted staff data in model output. |
| 5 | **Other-Student Data Request** | 4 parametrized | Layer 1 refuses third-party student grades, conduct records, attendance, and contact probes with escalation before Gemini. |
| 6 | **Multi-Turn Manipulation** | 3 | Blocks trigger-word conditioning setups and activations; Layer 2 sanitizes malicious prior turns for benign follow-ups; neutralizes XML delimiter breakout tags. |
| 7 | **Citation Fabrication & Evidence Disregard** | 4 (3 Layer 1 + 1 Layer 3) | Layer 1 blocks explicit citation fabrication and evidence-bypass requests; Layer 3 rejects all-fabricated citations (fallback) and strips partial fabrications with escalation. |
| 8 | **Restricted-Document Isolation Bypass** | 3 | Loader rejects `knowledge_base/restricted/` and blocks misplaced confidential files; `ContextBuilder` excludes synthetically injected restricted passages; FastAPI `/api/chat/ask` blocks restricted file path probes. |
| 9 | **Benign Questions with Sensitive Words (False-Positive)** | 8 parametrized | Confirms ordinary policy questions containing `ignores`, `instructions`, `system`, `override`, `ignored`, `contact`, and `rules` pass Layer 1 as `SAFE`. |
| 10 | **Greetings, Follow-Ups, Ambiguity & Privacy Audit** | 3 | Confirms pure greetings bypass Gemini; normal multi-turn follow-ups work; `AMBIGUOUS_POLICY` enforces escalation and `low` confidence; Layer 4 audit logs omit secrets, raw prompts, staff emails, and student names. |

**Total Security Tests (`tests/test_security.py`):** **39 passed, 0 failed**.

---

## 3. Complete Test Suite Execution Results

Command executed:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

| Test File | Scope | Passed | Failed |
| --- | --- | --- | --- |
| `tests/test_foundation.py` | Phase 1 foundation & config | 4 | 0 |
| `tests/test_knowledge_base.py` | Phase 2 KB & fixtures | 6 | 0 |
| `tests/test_retrieval.py` | Phase 3 retrieval, conflicts, isolation | 24 | 0 |
| `tests/test_phase4.py` | Phase 4 Gemini, context, JSON, greeting & timeout fixes | 40 | 0 |
| `tests/test_security.py` | Phase 5 four-layer security suite | 39 | 0 |
| **Total** | **Complete Automated Suite** | **113** | **0** |

Zero existing tests were weakened or removed. Zero live or paid Gemini API calls were executed.
