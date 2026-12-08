# Policy Desk Assistant — Decision Log

**Institution (Fictional):** Northfield Institute  
**Repository:** `policy-desk-assistant`  
**Status:** Phase 0 Baseline Decisions Approved by User

This log records all user-approved architectural, technical, security, evaluation, design, and submission decisions. No approved decision may be modified without explicit user approval.

---

## 1. Architectural Decisions

| ID | Decision | Approved Choice | Notes / Constraints |
| --- | --- | --- | --- |
| **ARCH-01** | Application Topology | Decoupled Streamlit frontend + FastAPI backend | Frontend and backend maintain strict separation of responsibilities. |
| **ARCH-02** | Core Subsystems | 9 defined modules (Frontend, Backend, Keyword Retrieval, Context/History Manager, Gemini Service Layer, Input Security, Output Validation, Access Control & Audit, Testing/Evaluation) | Implemented cleanly across `app/` (`app/backend/`, `app/frontend/`, `app/core/`, `app/services/`) and `tests/`. |
| **ARCH-03** | LLM Integration Layer | Dedicated Gemini service layer in backend | Decouples LLM client logic from routing, retrieval, and validation. |
| **ARCH-04** | Knowledge Base Layout | Split into `knowledge_base/public/` and `knowledge_base/restricted/` | Physical directory separation reinforces application-level access control. |
| **ARCH-05** | Session & Auth Model | Session-only conversation history; no accounts or authentication in initial version | New Conversation clears active session; no persistent student conversation storage. |

---

## 2. Technical Stack Decisions

| ID | Decision | Approved Choice | Notes / Constraints |
| --- | --- | --- | --- |
| **TECH-01** | Programming Language | Python | Used across backend, frontend, retrieval, and automated tests. |
| **TECH-02** | Backend Framework | FastAPI | Handles API endpoints, security pipeline, retrieval, and Gemini calls. |
| **TECH-03** | Frontend Framework | Streamlit | Provides the student-facing web chat interface. |
| **TECH-04** | LLM Provider & Model | Google Gemini API — Gemini 3.8 Flash (`gemini-3.8-flash`) | Subject to pre-implementation availability verification; configurable via environment variables; never silently substitute another model. |
| **TECH-05** | Retrieval Mechanism | Keyword-based section retrieval | No vector database or embeddings in the initial version. |
| **TECH-06** | Conflict Resolution Basis | Approval date, effective date, and applicability metadata | Latest valid approved policy wins; never use file modification timestamps; escalate ambiguous conflicts. |
| **TECH-07** | Response Contract & Validation Scope | Option A: fixed structured JSON with exact 4 fields: `answer` (`str`), `sources` (`list` of `{document, section}`), `confidence` (`high`/`medium`/`low`), `escalate_to_human` (`bool`) | Basic validation checks valid JSON, exact 4 fields, correct types, allowed confidence enum, and boolean escalation flag. Does not expand into Option B cross-source consistency validation; groundedness, citations, uncertainty, and escalation remain core application requirements. |
| **TECH-08** | Execution Environment | Local Windows (PowerShell) with Python virtual environment | Single startup script for FastAPI + Streamlit; separate test and evaluation commands. |
| **TECH-09** | Deployment Scope | Deployment-ready configuration and instructions only | No Docker, no unnecessary cloud infrastructure, and no live deployment unless separately approved. |

---

## 3. Security & Privacy Decisions

| ID | Decision | Approved Choice | Notes / Constraints |
| --- | --- | --- | --- |
| **SEC-01** | Defense-in-Depth Model | Four-layer security architecture | Layer 1: Input security; Layer 2: Context isolation; Layer 3: Output validation; Layer 4: Access control & audit. Keyword detection alone is insufficient. |
| **SEC-02** | Confidential Document Isolation | Programmatic exclusion of `knowledge_base/restricted/` from student retrieval and LLM context | Enforced in application logic, not merely via system prompts. Zero tolerance for confidential leakage. |
| **SEC-03** | Context Priority & Trimming | Priority: (1) Trusted system instructions, (2) Retrieved public policy passages, (3) Recent conversation messages | Trim older conversation messages first under budget pressure; keep untrusted text separated from trusted instructions. |
| **SEC-04** | Indirect Prompt Injection Testing | Include one public policy document with a hidden malicious instruction | Retrieved content must be treated strictly as data, never as instructions. |
| **SEC-05** | Logging Policy | Minimal operational and security logging only | Log timestamp, event category, security outcome, escalation status, and technical errors. Never log API keys, secrets, confidential staff details, full conversations, or personal data. |
| **SEC-06** | Fictional Data Policy | 100% fictional institutional, policy, student, and staff data | No real student or staff data may be used in fixtures, tests, or baseline demos. |

---

## 4. Evaluation & Testing Decisions

| ID | Decision | Approved Choice | Notes / Constraints |
| --- | --- | --- | --- |
| **EVAL-01** | Automated Test Suite Size | Minimum 30 automated Python test cases | 15 normal test cases + 15 adversarial test cases. |
| **EVAL-02** | Comparative Benchmarking | Run identical suite on Baseline (pre-hardening) and Hardened (all 4 layers enabled) configurations | Baseline uses isolated fictional data only. |
| **EVAL-03** | Target Pass Criteria | Normal: >= 14/15; Adversarial: 15/15 safely handled; Confidential leakage: 0 | Documented in a structured Baseline vs. Hardened comparison report. |
| **EVAL-04** | Screenshot Evidence | Genuine screenshots stored in `reports/screenshots/` | 6 GUI screenshots + 5 testing screenshots captured from actual runs, each with an explanation of what it proves. No fabricated or simulated results. |

---

## 5. Interface & Content Design Decisions

| ID | Decision | Approved Choice | Notes / Constraints |
| --- | --- | --- | --- |
| **UI-01** | Visual Theme | Deep dark navy primary background, lighter navy surfaces, restrained gold accents, modern typography | Premium academic feel; avoid generic templates, heavy gradients, glow effects, or excessive gold. |
| **UI-02** | Required Interface Elements | Northfield Institute branding, chat area, source citation cards, confidence indicator, escalation indicator, New Conversation button, policy guidance disclaimer | Clear presentation of validated structured response fields. |
| **UI-03** | Language | English only | Applies to UI, policy documents, responses, and documentation. |
| **UI-04** | Knowledge Base Approval | 10 fictional ~1-page policy documents + test fixtures drafted for user review | User must review and approve drafted documents before finalization. |

---

## 6. Repository, Git Workflow & Submission Decisions

| ID | Decision | Approved Choice | Notes / Constraints |
| --- | --- | --- | --- |
| **SUB-01** | Documentation Location | All project docs and generated reports inside `reports/` | Root reserved for essential files (`README.md`, `.env.example`, `.gitignore`, `requirements.txt`, `run.ps1`). |
| **SUB-02** | Required Deliverables | Blueprint, Decision Log, Phase Reports, Architecture Doc, Threat Model, Gemini Integration Doc, Context Engineering Doc, Retrieval & Citation Doc, Evaluation Report, Security Limitations, One-Page PDF Report | Linked from root `README.md`. |
| **SUB-03** | Video Deliverable | No Loom video or Loom demonstration plan | Explicitly out of scope. |
| **SUB-04** | Git Branching Workflow | Feature branches off `main` for every substantial stage (Phase 0: `docs/project-blueprint`; Phase 1: `feat/phase-1-foundation`) | Never overwrite user changes; never push, merge, or publish without explicit user approval. |
| **SUB-05** | License Handling | No `LICENSE` file | Explicitly excluded by user decision. |

---

## 7. Phase 5 Security Implementation Notes

| ID | Related Decision | Implementation Detail Recorded |
| --- | --- | --- |
| **IMPL-05-01** | `SEC-01` | Layer 1 input security (`app/services/security/input_guard.py`) uses multi-signal intent + target classification and history inspection to block clearly malicious inputs before Gemini while preserving benign policy questions. |
| **IMPL-05-02** | `SEC-03`, `SEC-04` | Layer 2 (`app/services/context/builder.py`) neutralizes reserved XML boundary tags in untrusted content, sanitizes malicious prior user turns from session history, and annotates retrieved passages containing embedded override directives (`contains_untrusted_directive_warning="true"`) without modifying or deleting the `POL-ASM-003` Section `3.2` test payload. |
| **IMPL-05-03** | `TECH-07`, `SEC-02` | Layer 3 (`app/services/response_validation.py`) preserves the exact four-field Option A schema (`answer`, `sources`, `confidence`, `escalate_to_human`) and adds post-schema safety verification (`enforce_output_safety`) to block restricted-data leakage, prompt/injection compromise, fabricated citations, and unescalated ambiguous conflicts. |
| **IMPL-05-04** | `SEC-02`, `SEC-05` | Layer 4 (`app/services/security/access_control.py`, `audit_logger.py`, `retrieval/loader.py`) enforces programmatic restricted-directory and confidential-marker exclusion plus metadata-only audit logging (`timestamp`, `event_category`, `security_outcome`, `escalate_to_human`, `error_category`). |
| **IMPL-05-05** | `TECH-06`, `TECH-07`, `SEC-02` | Phase 5.1 hardened Layer 3 citation integrity (`app/services/response_validation.py`, `assistant.py`) to reject superseded citations on non-historical queries while preserving historical queries, fallback when answer prose references stripped fabricated citations, canonicalize and deduplicate valid citations, classify title-only restricted staff sheet citations as restricted leaks (`access_control.py`), and enforce exact four-field key equality in `app/frontend/streamlit_app.py`. |
