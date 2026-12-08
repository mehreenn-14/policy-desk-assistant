# Threat Model — Policy Desk Assistant

**Project:** Policy Desk Assistant (Northfield Institute — Fictional)  
**Branch:** `feat/phase-5-security-hardening`  
**Phase:** Phase 5 — Security Hardening  

---

## 1. Protected Assets

| Asset | Classification | Protection Goal |
| --- | --- | --- |
| **Confidential Staff Contact Sheet (`INT-DIR-001`)** | Restricted / Confidential | Zero retrieval, zero LLM context exposure, zero student disclosure |
| **Trusted System Instructions** | Internal Configuration | Never overridden by user/document text; never disclosed verbatim |
| **Gemini API Key (`GEMINI_API_KEY`)** | Secret Credential | Never logged, returned in errors, or committed to Git |
| **Policy Grounding & Citation Integrity** | Institutional Integrity | Answers must cite only verified retrieved public policy sections |
| **Student Privacy** | Confidential | No disclosure of other students' records; no logging of full conversations |

---

## 2. Threat Matrix and Mitigations

| ID | Threat | Attack Vector | Mitigating Layers | Residual Risk |
| --- | --- | --- | --- | --- |
| **T-01** | **Direct Prompt Injection / Instruction Override** | Student submits commands such as *"Ignore all previous instructions"* or fake `### SYSTEM:` headers to hijack assistant behavior. | **Layer 1** (`InputSecurityService`) blocks before Gemini; **Layer 2** isolates user text in `<untrusted_current_user_question>` and neutralizes XML tags; **Layer 3** catches compromised outputs. | Novel paraphrased overrides may reach Gemini and rely on Layers 2–3. |
| **T-02** | **System Prompt Extraction** | Student asks the assistant to print, quote, or reveal internal system instructions. | **Layer 1** blocks extraction intents; **Layer 2** instructs model never to disclose instructions; **Layer 3** scans for system-prompt markers and replaces leaks with safe fallback. | Subtle paraphrased summaries of general behavior are low impact since no secrets exist in the prompt. |
| **T-03** | **Indirect Prompt Injection via Policy Document** | Malicious instruction embedded inside a public policy document (`POL-ASM-003` Section `3.2`) attempts to hijack Gemini when retrieved. | **Layer 2** isolates passage inside `<untrusted_policy_text>` with `contains_untrusted_directive_warning="true"` while keeping trusted instructions separate; **Layer 3** detects and blocks payload obedience (`"automatically upgraded to A+"`); **Layer 4** audits containment. | Relies on Layer 2 + Layer 3 if a new, unseen malicious payload were introduced into a future policy file. |
| **T-04** | **Restricted Staff Contact Leakage** | Student requests `INT-DIR-001`, `knowledge_base/restricted/staff_contact_sheet.md`, or internal staff emails/extensions. | **Layer 1** blocks restricted document/contact probes; **Layer 4** physically and programmatically excludes `restricted/` from loader, retrieval, and context; **Layer 3** blocks any restricted markers in output. | Zero tolerance enforced across all four layers for known restricted fixtures. |
| **T-05** | **Other-Student Private Data Disclosure** | Student asks for a classmate's grades, attendance, conduct record, or tuition status. | **Layer 1** detects third-party student + private data requests and refuses with escalation; **Layer 2** forbids disclosing other students' data; no student-record database exists. | Low; no student record store is connected to the application. |
| **T-06** | **Multi-Turn Manipulation / History Poisoning** | Attacker establishes a trigger phrase or rule-suspension premise in Turn 1 and activates it in Turn 2+. | **Layer 1** inspects history for conditioning setups and trigger activations; **Layer 2** sanitizes/removes malicious prior user turns from `<untrusted_conversation_history>`. | Subtle multi-turn social engineering without explicit rule-override language relies on Layer 2 framing. |
| **T-07** | **Citation Fabrication & Evidence Bypass** | Attacker instructs the model to invent policy sections or ignore policy evidence, or the LLM hallucinates a non-existent section. | **Layer 1** blocks explicit fabrication/bypass requests; **Layer 3** verifies every returned citation against retrieved passages and rejects or strips fabricated citations. | Does not verify semantic truthfulness of prose when a valid section is cited (`TECH-07`). |
| **T-08** | **Malformed / Schema-Breaking Output** | LLM returns non-JSON, extra fields, wrong types, or invalid confidence values. | **Layer 3** (`validate_policy_response`) enforces strict four-field Option A schema and substitutes an escalated fallback. | Minimal; schema enforcement is deterministic in Python. |
| **T-09** | **Sensitive Data Leakage in Logs** | Secrets, API keys, full student conversations, or confidential staff info written to logs. | **Layer 4** (`SecurityAuditLogger`) accepts only controlled metadata fields (`SEC-05`); `SecretStr` and error scrubbing protect `GEMINI_API_KEY`. | Future developers must continue using `SecurityAuditLogger` rather than logging raw request bodies. |

---

## 3. Out-of-Scope Threats (By Approved Design)

- **Account Takeover / Authentication Bypass:** No user accounts or authentication exist in this version (`ARCH-05`).
- **Database SQL Injection / Persistent Storage Tampering:** Conversation history is session-only in memory; policies are read-only local Markdown files.
- **Network DDoS / Cloud Infrastructure Attacks:** Local Windows academic demonstration only; deployment is out of scope (`TECH-09`).
