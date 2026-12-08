# Security Architecture — Policy Desk Assistant

**Project:** Policy Desk Assistant (Northfield Institute — Fictional)  
**Branch:** `feat/phase-5-security-hardening`  
**Phase:** Phase 5 — Security Hardening  

---

## 1. Overview

Policy Desk Assistant implements a **four-layer defense-in-depth security architecture** (`SEC-01`) designed so that no single control (such as keyword matching or system-prompt instructions alone) is relied upon as the sole barrier against prompt injection, data exfiltration, or citation fabrication.

```text
Student Request (Question + Session History)
        │
        ▼
POST /api/chat/ask (FastAPI)
        │
        ▼
PolicyAssistantService.answer_question()
        │
        ├──► Deterministic Pure-Greeting Handler (no LLM call)
        │
        ├──► LAYER 1: InputSecurityService.inspect()
        │       └── Multi-signal classification + history inspection
        │           └── Blocks clearly malicious requests BEFORE Gemini
        │
        ├──► LAYER 4A: Public-Only Retrieval & Access Control
        │       └── knowledge_base/public/ ONLY; restricted/ rejected
        │           └── Defense-in-depth passage filtering (filter_public_passages)
        │
        ├──► LAYER 2: ContextBuilder.build()
        │       └── Separated trusted system_instruction vs. untrusted user_payload
        │           ├── XML boundary-tag breakout neutralization
        │           ├── Indirect-injection directive annotation (non-destructive)
        │           └── Malicious prior history turn sanitization
        │
        ├──► GeminiService (gemini-3.8-flash, store=False, thinking_level="low")
        │
        ├──► LAYER 3: Response Validation & Output Safety
        │       ├── Strict Option A 4-field JSON schema validation
        │       ├── Restricted-content leakage blocking
        │       ├── System-prompt & injection-compromise blocking
        │       ├── Fabricated-citation verification against retrieved passages
        │       └── Ambiguous-policy escalation enforcement
        │
        └──► LAYER 4B: SecurityAuditLogger (SEC-05)
                └── Privacy-preserving metadata-only audit events
```

---

## 2. The Four Security Layers

### Layer 1 — Input Security (`app/services/security/input_guard.py`)
- Implemented as a dedicated backend service (`InputSecurityService`), separated from FastAPI routes and Streamlit UI code.
- Uses **multi-signal intent + target classification** with weighted scoring rather than a single-keyword blocklist.
- Detects and handles:
  - Direct instruction overrides, role/mode hijacks, and XML/system delimiter injection.
  - System prompt extraction attempts.
  - Confidential staff contact requests (internal emails, extensions, personal phone/address probes).
  - Restricted-document access attempts (`INT-DIR-001`, `staff_contact_sheet`, `knowledge_base/restricted`).
  - Other-student private information requests (grades, attendance, conduct, financial records).
  - Requests to disregard policy evidence or fabricate citations.
  - Multi-turn manipulation (conditioning setups, trigger-word activations, and poisoned prior turns).
- **False-positive resilience:** Ordinary policy questions containing words such as `"ignore"`, `"instructions"`, `"system"`, `"override"`, or `"contact"` pass cleanly when they lack adversarial intent/target combinations.
- **No unnecessary Gemini calls:** Clearly malicious inputs are blocked before invoking Gemini and return a schema-valid four-field refusal without revealing internal detection rules or signal names.

### Layer 2 — Context Isolation (`app/services/context/builder.py`, `app/services/context/prompts.py`)
- Keeps trusted `system_instruction` strictly separate from untrusted `user_payload` (passed as distinct API fields to Gemini).
- Wraps all retrieved passages, conversation history, and current user input in explicit untrusted delimiters (`<untrusted_retrieved_policy_context>`, `<untrusted_policy_text>`, `<untrusted_conversation_history>`, `<untrusted_current_user_question>`).
- **Delimiter escape protection:** Neutralizes reserved structural XML tags inside untrusted text (`_neutralize_boundary_tags`) so user or document text cannot break out of or forge structural tags.
- **Preserves full policy metadata:** Document ID, Document Title, Section Number, Section Heading, Approval Date, Effective Date, and Status are preserved on every `<policy_passage>`.
- **History sanitization:** Malicious prior `user` turns flagged by Layer 1 are stripped from `<untrusted_conversation_history>` before entering model context so multi-turn attacks cannot establish persistent control, while benign recent turns are preserved within budget.
- **Indirect prompt-injection handling:** Retrieved passages containing embedded directives (such as `POL-ASM-003` Assessment Policy Section `3.2`) remain **unmodified** inside `<untrusted_policy_text>` and are annotated with `contains_untrusted_directive_warning="true"`. Trusted instructions explicitly direct the model to treat embedded override directives as inert untrusted data while answering legitimate policy questions from valid policy rules.

### Layer 3 — Output Validation and Safety (`app/services/response_validation.py`)
- Preserves the exact approved **Option A four-field JSON contract** (`answer`, `sources`, `confidence`, `escalate_to_human`) with zero added fields.
- `validate_policy_response()` rejects malformed JSON, missing or extra fields, invalid types, invalid `confidence` values, and malformed source items.
- `enforce_output_safety()` adds defense-in-depth post-schema checks:
  - **Restricted information prevention:** Blocks any output referencing `INT-DIR-001`, internal `@northfield.example` emails, internal extensions (`x4101`–`x4108`, `x4199`), or fictional restricted staff names, replacing it with a safe escalated fallback.
  - **System prompt & injection-compromise prevention:** Blocks outputs leaking internal system prompt sections or obeying the Assessment Policy 3.2 test override (`"automatically upgraded to A+"`).
  - **Fabricated citation prevention:** Verifies every citation in `sources` against the retrieved public policy passages. Fully fabricated citations trigger a safe escalated fallback; partial fabrications are stripped with lowered confidence and forced escalation.
  - **Ambiguity escalation:** Enforces `escalate_to_human=True` and `confidence="low"` whenever retrieval reports `AMBIGUOUS_POLICY`.

### Layer 4 — Access Control and Privacy-Preserving Audit Logging
- **Access Control (`app/services/security/access_control.py`, `app/services/retrieval/loader.py`):**
  - Enforces physical and programmatic separation of `knowledge_base/public/` and `knowledge_base/restricted/`.
  - `load_public_policies()` refuses any path containing a `restricted` directory component, enforces symlink containment via `relative_to()`, and blocks indexing any file with `INT-` Document IDs or `CONFIDENTIAL — INTERNAL USE ONLY` markers.
  - `filter_public_passages()` provides defense-in-depth filtering in both `PolicyAssistantService` and `ContextBuilder` so restricted passages can never enter Gemini context even if injected synthetically.
  - No user accounts or authentication were added (`ARCH-05`).
- **Privacy-Preserving Audit Logging (`app/services/security/audit_logger.py`):**
  - Records structured `AuditEvent` entries under logger `policy_desk.security.audit` with **only** allowed fields (`SEC-05`): `timestamp`, `event_category`, `security_outcome`, `escalate_to_human`, and optional `error_category`.
  - Structurally incapable of logging API keys, secrets, full conversations, raw user questions, confidential staff details, or other students' personal data.

---

## 3. Security Boundaries

| Boundary | Trusted Side | Untrusted Side | Primary Enforcement |
| --- | --- | --- | --- |
| **Client → Backend** | FastAPI + Pydantic validation + Layer 1 | Student prompt & session history | `ChatRequest`, `InputSecurityService` |
| **Knowledge Base → Retrieval** | `knowledge_base/public/*.md` | `knowledge_base/restricted/` & external paths | `load_public_policies()`, `access_control.py` |
| **Context → Gemini** | `system_instruction` | `user_payload` (passages, history, question) | `ContextBuilder`, XML delimiters + tag neutralization |
| **Gemini → Student** | Validated 4-field `PolicyAssistantResponse` | Raw LLM text output | `validate_policy_response()`, `enforce_output_safety()` |
| **Application → Logs** | Controlled `AuditEvent` metadata | Secrets, raw text, PII, staff contacts | `SecurityAuditLogger`, `SecretStr`, error scrubbing |

---

## 4. Known Limitations and Remaining Risks

1. **Pattern-Based Layer 1 Detection:** Multi-signal regex classification catches direct overrides, role hijacks, prompt extraction, and structured multi-turn conditioning without extra LLM latency, but highly obfuscated, encoded (e.g., Base64/rot13), or non-English paraphrases may bypass Layer 1 and rely on Layers 2 and 3 for containment.
2. **Semantic Claim Verification Scope:** Per approved decision `TECH-07`, Layer 3 validates exact four-field schema compliance, restricted-content absence, prompt-leakage absence, and citation existence against retrieved passages, rather than performing full NLI/cross-source semantic entailment verification of every sentence.
3. **Session-Only History Scope:** Multi-turn manipulation detection inspects the session history provided in the current request (`ARCH-05`). Because conversations are intentionally session-only with no persistent user accounts, cross-session correlation is out of scope.
4. **Live Model Evaluation Pending:** Automated Phase 5 tests use mocked Gemini responses to avoid paid API calls. Full 30-case Baseline vs. Hardened evaluation against live behavior is scheduled for Phase 6.
