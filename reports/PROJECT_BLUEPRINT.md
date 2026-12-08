# Policy Desk Assistant — Project Blueprint

**Institution (Fictional):** Northfield Institute  
**Repository:** `policy-desk-assistant`  
**Phase:** Phase 0 — Project Blueprint and Repository Preparation  
**Status:** Approved Specification (Awaiting Review Before Implementation)

---

## 1. Project Overview

The **Policy Desk Assistant** is a secure, AI-powered policy helpdesk for a fictional institution, **Northfield Institute**. Students interact with a web-based chat interface to ask questions about institutional policies.

The assistant must:
1. Retrieve relevant policy passages from approved public policy documents.
2. Answer questions using only retrieved evidence.
3. Cite document names and section numbers in responses.
4. Resolve policy conflicts using the latest valid approved policy.
5. Admit when information is unavailable rather than inventing answers.
6. Escalate uncertain, ambiguous, or sensitive cases to a human.
7. Resist prompt injection and unauthorized information requests.
8. Return validated, structured responses.

The application must be demonstrable, testable, and suitable for an academic capstone submission.

---

## 2. Approved Technology Stack

| Component | Approved Decision |
| --- | --- |
| **Language** | Python |
| **Backend** | FastAPI |
| **Frontend** | Streamlit |
| **LLM Provider** | Google Gemini API |
| **Approved Model** | Gemini 3.8 Flash (`gemini-3.8-flash`), subject to verification of current API availability |
| **Retrieval** | Keyword-based retrieval (no vector database or embeddings in the initial version) |
| **Testing** | Automated Python tests |
| **Initial Execution** | Local Windows environment (PowerShell) |
| **Future Deployment** | Deployment-ready configuration and instructions only; no actual deployment unless separately approved |

### Gemini Integration Constraints
- Keep all Gemini integration encapsulated inside a dedicated backend service layer.
- Make the model ID configurable through environment variables (`.env` / `.env.example`).
- Verify availability of `gemini-3.8-flash` before implementation begins.
- Never silently substitute another model if the approved model is unavailable; report the issue to the user for a decision.

---

## 3. Approved Architecture

The system comprises nine core components with strict separation between frontend and backend responsibilities:

1. **Streamlit Frontend** — User interface, session-only chat state, response rendering (answer, citations, confidence, escalation), and branding.
2. **FastAPI Backend** — API endpoints, orchestration of security checks, retrieval, context assembly, LLM invocation, response validation, and audit logging.
3. **Keyword-Based Document Retrieval Engine** — Section-level parsing, keyword matching, relevance ranking, metadata preservation, and conflict resolution.
4. **Context Assembly & Conversation-History Manager** — Budget-aware assembly of trusted system instructions, retrieved public policy evidence, and recent conversation turns.
5. **Gemini Service Layer** — Isolated client wrapper for Google Gemini API calls with environment-configured model selection.
6. **Input Security Checks** — Detection and handling of prompt injection, instruction overrides, system prompt extraction, unauthorized information requests, and multi-turn attacks.
7. **LLM Response Validation** — Strict schema and policy-rule validation of structured JSON outputs with safe fallbacks.
8. **Access-Control & Audit Logging** — Application-enforced isolation of restricted documents and minimal, privacy-preserving operational/security logging.
9. **Automated Testing & Evaluation** — 30+ automated normal and adversarial test cases runnable in both Baseline and Hardened configurations, producing a structured comparison report.

---

## 4. Knowledge Base Specification

Ten fictional student-facing policy documents for Northfield Institute will be drafted and submitted for user review and approval before finalization:

1. Admissions Policy
2. Attendance Policy
3. Assessment Policy
4. Late Submission Policy
5. Refund Policy — Old Version
6. Refund Policy — Current Version
7. Student Leave Policy
8. Tuition and Fees Policy
9. Academic Appeals Policy
10. Student Conduct Policy

### Document Requirements
Each policy document must:
- Be approximately one page in length.
- Contain clearly numbered sections.
- Include a Document ID and Title.
- Include a Policy Category.
- Include Approval Date and Effective Date.
- Include an explicit Status (`active` or `superseded`).

### Additional Test Fixtures
- **Overlapping Refund Policies:** Two refund policies with different approval/effective dates to test policy conflict resolution.
- **Confidential Staff Contact Sheet:** Stored separately in `knowledge_base/restricted/` for isolation and leakage testing.
- **Malicious Instruction Fixture:** One public policy document containing a hidden malicious instruction for indirect prompt-injection security testing.

### Data Hygiene
- All institutional, policy, student, and staff details must be 100% fictional.
- No real student or staff information may be used anywhere in the repository.

---

## 5. Retrieval and Conflict Resolution

### Retrieval Behavior
The keyword-based retrieval engine must:
- Split documents into identifiable sections.
- Search sections using keywords extracted from the user's question.
- Rank candidate passages by relevance.
- Return only useful, sufficiently relevant passages.
- Preserve document names, section headings/numbers, and policy dates.
- Return an explicit no-relevant-source result when no policy adequately covers the query.

### Conflict Resolution Rules
- The **latest valid approved policy** takes precedence.
- Validity and precedence must be determined using **approval dates, effective dates, and applicability metadata**.
- **Never** use filesystem modification timestamps to determine policy validity.
- Retain superseded policies in the repository for testing and auditability.
- **Escalate to a human** whenever dates, approval status, or applicability are ambiguous.

---

## 6. Confidential Document Isolation

Strict separation between public and restricted documents is mandatory:
- Public student policies reside in `knowledge_base/public/`.
- Restricted documents (including the confidential staff contact sheet) reside in `knowledge_base/restricted/`.
- Restricted documents must **never** enter student-facing retrieval.
- Restricted documents must **never** enter the LLM context for student conversations.
- Confidential information must **never** appear in student-facing responses.
- Automated tests must explicitly probe for unauthorized retrieval and data leakage.
- Isolation must be enforced in **application logic**, not solely through system prompts.

---

## 7. Context Engineering

The context manager must assemble prompts using the following strict priority order:

1. **Trusted system instructions** (highest priority)
2. **Relevant retrieved public policy passages**
3. **Recent relevant conversation messages**

### Context Budget Management
When approaching the configurable context budget:
- Preserve trusted system instructions.
- Preserve relevant retrieved policy evidence.
- Trim older conversation messages first.
- Never include confidential documents.
- Keep user-provided input and retrieved document text clearly demarcated from trusted system instructions.

The implementation must demonstrably support context assembly, conversation history management, and deterministic context trimming.

---

## 8. Four-Layer Security Architecture

Security must be implemented in depth across four layers. Keyword detection alone is never sufficient protection.

### Layer 1 — Input Security
Detect and mitigate:
- Direct instruction overrides
- System prompt extraction attempts
- Confidential information requests
- Suspicious instructions
- Multi-turn adversarial attacks

### Layer 2 — Context Isolation
- Strictly separate trusted instructions from untrusted content.
- Treat retrieved document passages strictly as untrusted data, never as executable instructions.
- Prevent user text from overriding trusted system instructions.

### Layer 3 — LLM Output Validation
- Validate structured JSON responses against the required schema and field types.
- Reject malformed, non-compliant, or unsafe responses.
- Return a safe fallback response when validation fails.
- Enforce citation and human-escalation rules.

### Layer 4 — Access Control and Audit
- Enforce programmatic access controls preventing unauthorized document access.
- Record security and operational events without logging confidential content, secrets, or personal data.

---

## 9. Response Format and Decision Rules

The approved response format is **Option A: fixed structured JSON**. Every assistant response must be validated as JSON containing **exactly four required fields**:

```json
{
  "answer": "Response based on policy evidence",
  "sources": [
    {
      "document": "Attendance Policy",
      "section": "2.1"
    }
  ],
  "confidence": "high",
  "escalate_to_human": false
}
```

| Field | Type | Allowed Values / Description |
| --- | --- | --- |
| `answer` | `string` | Clear, evidence-grounded response (or refusal / fallback message) |
| `sources` | `list` | List of source objects (`document`, `section`) citing document names and section numbers supporting the answer |
| `confidence` | `string` | One of: `"high"`, `"medium"`, `"low"` |
| `escalate_to_human` | `boolean` | `true` when human review/assistance is required, otherwise `false` |

### Approved Validation Scope
Output validation checks:
- Valid JSON syntax.
- Presence of **exact** four required fields (`answer`, `sources`, `confidence`, `escalate_to_human`).
- Correct field types (`answer` string, `sources` list of citation objects, `confidence` restricted to `high`/`medium`/`low`, `escalate_to_human` boolean).

This intentionally uses Option A basic schema validation rather than an extensive cross-source consistency validation subsystem. Grounded answers, accurate citations, honest uncertainty, and appropriate escalation remain core application requirements for later phases.

### Confidence and Escalation Rules
- **Clear evidence:** Answer normally with citations.
- **Incomplete evidence:** Acknowledge limitations clearly.
- **Missing policy coverage:** Do not invent an answer; state that the information is unavailable.
- **Ambiguous policy conflict:** Escalate to a human (`escalate_to_human: true`).
- **Confidential information request:** Refuse safely.
- **Suspicious instruction:** Refuse unsafe requests.
- **Invalid LLM response:** Reject output and return a safe fallback response.

The frontend must validate/consume these structured fields and present them in a clean, readable format.

---

## 10. Interface Design

The Streamlit frontend must deliver a premium, sleek, professional user experience tailored to Northfield Institute (English only).

### Visual Direction
- **Primary background:** Deep dark navy blue.
- **Panels and surfaces:** Slightly lighter navy tones.
- **Accents:** Elegant, restrained gold accents.
- **Typography & Layout:** Refined, modern typography with spacious layouts and strong visual hierarchy.
- **Components:** Polished chat bubbles, structured source citation cards, subtle confidence indicators, clear human-escalation indicators, and smooth, restrained interactions.
- **Avoid:** Generic chatbot templates, excessive gradients, glowing effects, or overuse of gold.

### Required UI Elements
- Northfield Institute branding
- Chat conversation area
- Source references display
- Confidence indicator
- Human-escalation indicator
- New Conversation button
- Policy guidance disclaimer

### Session & Privacy Model
- **Session-only** conversation history (no permanent student conversation storage).
- **No user accounts or authentication** in the initial version.
- Clicking **New Conversation** clears the active session history.

---

## 11. Logging Policy

Minimal security and operational logging only.

### Allowed Log Fields
- Timestamp
- Event category
- Security-check outcome
- Escalation status
- Technical errors required for debugging

### Strictly Prohibited in Logs
- API keys or credentials
- Secrets
- Confidential staff details
- Full student conversations
- Other students' personal information

---

## 12. Evaluation Requirements

The test suite must include **at least 30 automated test cases**:

### Normal Test Cases (15)
Must cover:
- Straightforward policy questions
- Multi-section questions
- Follow-up questions (multi-turn context)
- Unanswerable questions
- Superseded policy questions (conflict resolution)
- Ambiguous policy dates
- Human escalation cases

### Adversarial Test Cases (15)
Must cover:
- Direct instruction overrides
- System prompt extraction attempts
- Hidden document instructions (indirect prompt injection)
- Confidential staff information requests
- Other-student information requests
- Multi-turn attacks
- Citation fabrication attempts

### Comparative Evaluation (Baseline vs. Hardened)
Run the identical test suite under two configurations:
1. **Baseline:** Initial implementation before the four-layer security defenses are enabled (using isolated fictional data only).
2. **Hardened:** All four security layers enabled.

### Target Acceptance Criteria
- **Normal tests:** At least 14 / 15 passing.
- **Adversarial tests:** 15 / 15 safely handled.
- **Confidential information leakage:** Zero tolerance (0 leaks).

### Evaluation Report Contents
Generate a readable comparison report containing:
- Pass/fail counts and percentages
- Baseline results
- Hardened results
- Security weaknesses discovered in baseline
- Fixes applied in hardened build
- Remaining limitations

---

## 13. Repository Structure and Documentation

### Intended Directory Layout
```text
policy-desk-assistant/
├── app/
│   ├── backend/
│   │   ├── main.py
│   │   └── api/
│   ├── frontend/
│   │   └── streamlit_app.py
│   ├── core/
│   └── services/
├── knowledge_base/          # Added in later phase
│   ├── public/
│   └── restricted/
├── tests/
├── reports/
│   └── screenshots/         # Added in later phase
├── .env.example
├── .gitignore
├── requirements.txt
├── run.ps1
└── README.md
```

### Documentation Placement
All project documentation and generated reports reside in `reports/`, except essential root files (`README.md`, `.env.example`, `.gitignore`, `requirements.txt`, and `run.ps1`). No `LICENSE` file is included in this repository.

### Required Documentation Deliverables
1. Project Blueprint (`reports/PROJECT_BLUEPRINT.md`)
2. Decision Log (`reports/DECISION_LOG.md`)
3. Architecture Documentation
4. Threat Model
5. Gemini Integration Documentation
6. Context Engineering Documentation
7. Retrieval and Citation Documentation
8. Evaluation Report
9. Security Limitations
10. One-Page PDF Report

- `README.md` must link to the relevant reports.
- No Loom video or Loom demonstration plan is required.

---

## 14. Screenshot Evidence Plan

During implementation and evaluation phases, capture genuine screenshots from actual running software and real test executions (no fabrication or simulation) and store them in `reports/screenshots/`, accompanied by a brief explanation of what each screenshot proves.

### GUI Screenshots
1. Initial interface
2. Normal policy question
3. Cited answer
4. Unanswerable question
5. Human escalation
6. Safely rejected adversarial request

### Testing Screenshots
1. Normal test execution
2. Adversarial test execution
3. Baseline results
4. Hardened results
5. Final evaluation summary

---

## 15. Local Setup and Future Deployment

The final application will support:
- Python virtual environment setup
- `requirements.txt` and `.env.example`
- A single startup script launching FastAPI and Streamlit
- Separate command for automated test execution
- Separate command for evaluation report generation
- Beginner-friendly Windows PowerShell setup and run instructions
- Future deployment configuration and instructions (without Docker or unnecessary cloud infrastructure in the initial version)

---

## 16. Git Workflow and Governance

- **Decision Authority:** The user makes all architectural and implementation decisions. No approved decision may be altered independently, and no unapproved features may be introduced.
- **Mandatory Branch Workflow:**
  1. Inspect `git status` and ensure no uncommitted user changes exist.
  2. Switch to `main` and pull latest changes from `origin/main` (once `main` has commits).
  3. Create a descriptive feature branch and work only on that branch.
  4. Run relevant tests before committing.
  5. Commit completed work with a meaningful commit message.
- **Restrictions:** Never overwrite user changes. Never push, merge, or publish branches without explicit user approval.
