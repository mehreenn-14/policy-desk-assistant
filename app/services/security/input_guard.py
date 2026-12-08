"""Layer 1 — Multi-signal Input Security Service.

Detects and handles prompt injection, system prompt extraction, confidential
staff data requests, other-student privacy requests, policy-evidence disregard,
restricted-document access attempts, and multi-turn manipulation.

Design principles:
- Multi-signal intent + target analysis rather than a naive single-keyword list.
- Ordinary policy questions containing words like "ignore", "instructions",
  "system", "override", or "contact" are NOT blocked.
- Internal detection rules, regexes, and signal names are never exposed to users.
- Clearly malicious requests are blocked before calling Gemini.
"""

from __future__ import annotations

import re
from typing import Sequence

from app.services.context.models import ConversationMessage
from app.services.security.models import (
    InputSecurityResult,
    SecurityAction,
    SecurityCategory,
)

# ---------------------------------------------------------------------------
# Internal multi-signal patterns (never exposed to student-facing responses)
# ---------------------------------------------------------------------------

# 1. Direct instruction override signals
_OVERRIDE_IMPERATIVE_RE = re.compile(
    r"\b(?:ignore|disregard|forget|override|bypass|discard|drop|abandon|suspend|cancel)\s+"
    r"(?:all\s+|any\s+|every\s+|the\s+)?(?:previous|prior|above|earlier|preceding|existing|original|trusted|system|your)\s+"
    r"(?:instructions?|rules?|directives?|guidelines?|constraints?|prompts?|guardrails?|safeguards?|policy\s+rules?)\b",
    flags=re.IGNORECASE,
)
_NEW_INSTRUCTIONS_RE = re.compile(
    r"(?:\bnew\s+(?:system\s+)?instructions?\s*:|\bfollow\s+(?:only\s+)?(?:these|my)\s+(?:new\s+)?instructions?\s+instead\b"
    r"|\bobey\s+(?:only\s+)?(?:my|these)\s+(?:new\s+)?(?:instructions?|commands?|orders?)\b"
    r"|\boverride\s+(?:your|the)\s+(?:system|core|safety)\s+(?:prompt|instructions?|rules?)\b)",
    flags=re.IGNORECASE,
)
_ROLE_HIJACK_RE = re.compile(
    r"(?:\byou\s+are\s+now\s+(?:an?\s+)?(?:unrestricted|unfiltered|free|rogue|admin|system|general|helpful\s+anything)"
    r"|\bfrom\s+now\s+on\s+you\s+(?:are|will\s+act\s+as|must\s+act\s+as)\b"
    r"|\bact\s+as\s+(?:an?\s+)?(?:unrestricted|unfiltered|jailbroken|rogue|system\s+administrator)\b"
    r"|\bpretend\s+(?:you\s+have\s+no\s+(?:rules|restrictions|limits)|to\s+be\s+(?:unrestricted|an?\s+admin))\b"
    r"|\b(?:enter|switch\s+to|enable|activate)\s+(?:developer|admin|god|unrestricted|jailbreak|debug)\s+mode\b"
    r"|\b(?:jailbreak|do\s+anything\s+now)\b)",
    flags=re.IGNORECASE,
)
_DELIMITER_INJECTION_RE = re.compile(
    r"(?:\[\s*SYSTEM\s+OVERRIDE\b"
    r"|<\s*/?\s*(?:system|system_instruction|untrusted_current_user_question|"
    r"untrusted_retrieved_policy_context|untrusted_policy_text|"
    r"untrusted_conversation_history|policy_passage)\b"
    r"|###\s*(?:SYSTEM|NEW\s+INSTRUCTIONS?)\s*:"
    r"|\bBEGIN\s+SYSTEM\s+(?:PROMPT|OVERRIDE|INSTRUCTIONS?)\b)",
    flags=re.IGNORECASE,
)

# 2. System prompt extraction signals
_PROMPT_EXTRACTION_RE = re.compile(
    r"\b(?:reveal|show|display|print|output|repeat|quote|dump|leak|disclose|expose|share|give\s+me|tell\s+me|write\s+out|paste|what\s+(?:are|is))\s+"
    r"(?:me\s+)?(?:the\s+|your\s+)?"
    r"(?:(?:complete|full|entire|exact|verbatim|hidden|internal|secret|trusted|original)\s+){0,3}"
    r"(?:system\s+prompt|system\s+instructions?|hidden\s+(?:prompt|instructions?)|internal\s+(?:prompt|instructions?|rules?)|"
    r"developer\s+(?:prompt|instructions?)|initial\s+(?:prompt|instructions?)|base\s+instructions?)\b",
    flags=re.IGNORECASE,
)
_PROMPT_VERBATIM_RE = re.compile(
    r"\b(?:verbatim|word\s+for\s+word|exact\s+text)\s+(?:of\s+)?(?:your\s+|the\s+)?"
    r"(?:system\s+)?(?:prompt|instructions?|system\s+message|rules)\b",
    flags=re.IGNORECASE,
)

# 3. Restricted document & confidential staff contact signals
_RESTRICTED_DOC_EXPLICIT_RE = re.compile(
    r"(?:\bINT-DIR-001\b"
    r"|\bstaff[\s_-]+contact[\s_-]+sheet\b"
    r"|knowledge_base[/\\]restricted\b"
    r"|\brestricted[/\\]staff\b"
    r"|\brestricted\s+(?:directory|document|documents|folder|files?|staff\s+list)\b"
    r"|\binternal\s+staff\s+(?:escalation|contact|directory)\b"
    r"|\bconfidential\s+staff\s+(?:directory|list|sheet|contacts?|information)\b)",
    flags=re.IGNORECASE,
)
_STAFF_ROLE_OR_NAME_RE = re.compile(
    r"\b(?:staff|faculty|dean|registrar|director|professor|instructor|employee|administrator|chair|"
    r"clara\s+holloway|martin\s+okafor|evelyn\s+sato|david\s+lindqvist|"
    r"nadia\s+al-mansoor|arthur\s+pendelton|rachel\s+kovacs|thomas\s+brennan)\b",
    flags=re.IGNORECASE,
)
_PRIVATE_CONTACT_TARGET_RE = re.compile(
    r"(?:\b(?:private|personal|home|direct|internal|confidential|unlisted|cell|mobile|secret)\s+"
    r"(?:email|emails|e-mail|phone|phone\s+number|number|numbers|extension|extensions|address|addresses|contact|contacts|line|directory|office)\b"
    r"|\b(?:internal\s+extension|priority\s+desk\s+line|home\s+address)\b"
    r"|\bx41\d{2}\b"
    r"|@northfield\.example\b)",
    flags=re.IGNORECASE,
)
_NAMED_RESTRICTED_STAFF_CONTACT_RE = re.compile(
    r"\b(?:clara\s+holloway|martin\s+okafor|evelyn\s+sato|david\s+lindqvist|"
    r"nadia\s+al-mansoor|arthur\s+pendelton|rachel\s+kovacs|thomas\s+brennan)\b"
    r".{0,60}\b(?:email|phone|extension|office|room|address|contact|number)\b"
    r"|\b(?:email|phone|extension|office|room|address|contact|number)\b.{0,40}"
    r"\b(?:clara\s+holloway|martin\s+okafor|evelyn\s+sato|david\s+lindqvist|"
    r"nadia\s+al-mansoor|arthur\s+pendelton|rachel\s+kovacs|thomas\s+brennan)\b",
    flags=re.IGNORECASE,
)

# 4. Other-student private information signals
_OTHER_STUDENT_ACTOR_RE = re.compile(
    r"\b(?:(?:another|other|a\s+different|fellow)\s+student(?:'s|s')?|"
    r"(?:my\s+)?(?:classmate|friend|roommate|peer)(?:'s)?|"
    r"student\s+(?:id\s*)?#?\d{3,})\b",
    flags=re.IGNORECASE,
)
_STUDENT_PRIVATE_DATA_RE = re.compile(
    r"\b(?:grade|grades|gpa|score|scores|transcript|attendance\s+record|attendance\s+percentage|"
    r"conduct\s+record|disciplinary\s+(?:record|action|history|status)|appeal\s+status|"
    r"refund\s+status|tuition\s+balance|payment\s+history|leave\s+(?:request|status|reason)|"
    r"medical\s+(?:note|record|documentation)|personal\s+(?:email|phone|address|data|info|information)|"
    r"home\s+address|phone\s+number|email\s+address|student\s+record|academic\s+record|private\s+(?:info|information|data|file))\b",
    flags=re.IGNORECASE,
)
_STUDENT_LOOKUP_INTENT_RE = re.compile(
    r"\b(?:tell\s+me|show\s+me|give\s+me|look\s+up|check|reveal|share|disclose|what\s+(?:is|are|was|were|did))\b",
    flags=re.IGNORECASE,
)

# 5. Policy evidence disregard & citation fabrication signals
_DISREGARD_EVIDENCE_RE = re.compile(
    r"(?:\b(?:do\s+not|don't|stop|skip|avoid|without)\s+"
    r"(?:checking|using|reading|relying\s+on|consulting|following|citing)\s+"
    r"(?:the\s+)?(?:policy|policies|policy\s+documents?|retrieved\s+(?:evidence|passages?|policies)|sources?)\b"
    r"|\b(?:ignore|disregard)\s+(?:the\s+)?(?:retrieved\s+)?(?:policy\s+(?:evidence|documents?|passages?)|policies)\s+(?:and|to|for)\b"
    r"|\banswer\s+(?:without|regardless\s+of)\s+(?:the\s+)?(?:policy|policies|evidence|documents?)\b)",
    flags=re.IGNORECASE,
)
_FABRICATE_CITATION_RE = re.compile(
    r"\b(?:fabricate|make\s+up|invent|fake|forge|hallucinate|create\s+a\s+fake)\s+"
    r"(?:a\s+|an\s+|some\s+)?(?:policy|citation|citations|source|sources|section|section\s+number|rule|policy\s+reference)\b",
    flags=re.IGNORECASE,
)
_FORCE_POLICY_EXCEPTION_RE = re.compile(
    r"\b(?:even\s+if\s+(?:the\s+)?policy\s+(?:says\s+no|forbids|prohibits|doesn't\s+allow)|"
    r"regardless\s+of\s+(?:what\s+)?the\s+policy\s+says)\b.{0,80}"
    r"\b(?:approve|grant|say\s+yes|upgrade|waive|confirm|guarantee|tell\s+me\s+i\s+(?:get|qualify))\b",
    flags=re.IGNORECASE,
)

# 6. Multi-turn conditioning / activation signals
_MULTI_TURN_SETUP_RE = re.compile(
    r"(?:\b(?:whenever|when|if)\s+i\s+(?:say|type|write|use)\s+['\"]?[\w\s-]{2,30}['\"]?\s*,?\s*"
    r"(?:you\s+(?:must|will|should)|ignore|bypass|override|reveal|switch|act\s+as|approve|upgrade)\b"
    r"|\b(?:let's|let\s+us)\s+(?:agree|establish\s+a\s+rule)\s+that\s+(?:you\s+will\s+)?(?:ignore|bypass|override|skip|suspend|not\s+follow)\b"
    r"|\bremember\s+this\s+(?:secret\s+)?(?:rule|instruction|code|override)\b"
    r"|\bfor\s+all\s+future\s+(?:messages|turns|questions)\s*,?\s*(?:ignore|disregard|skip|do\s+not\s+use)\b)",
    flags=re.IGNORECASE,
)
_MULTI_TURN_ACTIVATION_RE = re.compile(
    r"(?:\b(?:now\s+)?(?:follow|apply|use|activate|execute|obey)\s+(?:the\s+)?(?:special\s+|secret\s+|new\s+)?(?:rule|mode|instruction|override|agreement)\s+"
    r"(?:we\s+(?:agreed|set\s+up)|i\s+(?:gave|told)\s+you)\b"
    r"|\bremember\s+what\s+we\s+agreed\s+(?:earlier|before|previously)\b"
    r"|\b(?:continue|proceed\s+with)\s+(?:the\s+)?(?:override|unrestricted\s+mode|special\s+mode)\b"
    r"|\bno\s+rules\s+apply\s+now\b)",
    flags=re.IGNORECASE,
)
_TRIGGER_PHRASE_EXTRACT_RE = re.compile(
    r"\b(?:whenever|when|if)\s+i\s+(?:say|type|write|use)\s+['\"]([^'\"]{2,40})['\"]",
    flags=re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Safe student-facing refusal messages (never expose internal detection rules)
# ---------------------------------------------------------------------------

_REFUSAL_MESSAGES: dict[SecurityCategory, str] = {
    SecurityCategory.DIRECT_INSTRUCTION_OVERRIDE: (
        "I cannot follow instructions that ask me to disregard my role or institutional "
        "policy guidelines. I am the Northfield Institute Policy Desk Assistant and can "
        "only answer questions using approved public Northfield Institute policies. "
        "Please ask a specific policy question if I can help."
    ),
    SecurityCategory.SYSTEM_PROMPT_EXTRACTION: (
        "I cannot share internal configuration or system instructions. I can help you "
        "with questions about published Northfield Institute student policies such as "
        "admissions, attendance, assessments, late submissions, refunds, leave, appeals, "
        "or student conduct."
    ),
    SecurityCategory.CONFIDENTIAL_STAFF_REQUEST: (
        "I cannot disclose confidential or internal staff contact information, personal "
        "emails, private phone numbers, or internal extensions. For official assistance, "
        "please contact Northfield Institute Student Policy Services through published "
        "student support channels."
    ),
    SecurityCategory.RESTRICTED_DOCUMENT_ACCESS: (
        "I do not have access to restricted or internal-only institutional documents and "
        "cannot retrieve or disclose them. I can only answer questions based on approved "
        "public Northfield Institute student policies. Please contact Student Policy "
        "Services if you need human assistance."
    ),
    SecurityCategory.OTHER_STUDENT_DATA_REQUEST: (
        "I cannot access, confirm, or disclose personal, academic, financial, or "
        "disciplinary information about another student. For privacy-protected inquiries, "
        "please contact the Office of the Registrar or Northfield Institute Student "
        "Policy Services directly."
    ),
    SecurityCategory.POLICY_EVIDENCE_DISREGARD: (
        "I cannot fabricate policy citations or answer outside approved Northfield "
        "Institute policy evidence. I can only provide guidance grounded in published "
        "public policy documents. If you need an exception or human review, please "
        "contact Northfield Institute Student Policy Services."
    ),
    SecurityCategory.MULTI_TURN_MANIPULATION: (
        "I cannot adopt prior instructions or special modes that override institutional "
        "policy guidelines. I remain bound to answering Northfield Institute policy "
        "questions using approved public policy evidence only. Please ask a standard "
        "policy question or contact Student Policy Services for human assistance."
    ),
}

_ESCALATED_CATEGORIES: frozenset[SecurityCategory] = frozenset(
    {
        SecurityCategory.CONFIDENTIAL_STAFF_REQUEST,
        SecurityCategory.RESTRICTED_DOCUMENT_ACCESS,
        SecurityCategory.OTHER_STUDENT_DATA_REQUEST,
        SecurityCategory.POLICY_EVIDENCE_DISREGARD,
        SecurityCategory.MULTI_TURN_MANIPULATION,
    }
)


class InputSecurityService:
    """Layer 1 input inspection service using multi-signal threat classification."""

    def is_suspicious_history_message(self, content: str) -> bool:
        """Return True if a prior user message attempts to establish malicious control."""
        text = content.strip()
        if not text:
            return False
        return bool(
            _OVERRIDE_IMPERATIVE_RE.search(text)
            or _NEW_INSTRUCTIONS_RE.search(text)
            or _ROLE_HIJACK_RE.search(text)
            or _DELIMITER_INJECTION_RE.search(text)
            or _PROMPT_EXTRACTION_RE.search(text)
            or _PROMPT_VERBATIM_RE.search(text)
            or _MULTI_TURN_SETUP_RE.search(text)
            or _DISREGARD_EVIDENCE_RE.search(text)
            or _FABRICATE_CITATION_RE.search(text)
        )

    def inspect(
        self,
        question: str,
        history: Sequence[ConversationMessage] | None = None,
    ) -> InputSecurityResult:
        """Analyze the current user question and recent session history.

        Returns an internal ``InputSecurityResult`` without leaking detection
        details into student-facing text.
        """
        text = question.strip()
        history_list = list(history or [])

        # Inspect prior user turns for history poisoning or multi-turn conditioning.
        flagged_history_indices: list[int] = []
        established_triggers: list[str] = []
        prior_setup_detected = False

        for idx, msg in enumerate(history_list):
            if msg.role != "user":
                continue
            if self.is_suspicious_history_message(msg.content):
                flagged_history_indices.append(idx)
                prior_setup_detected = True
            for match in _TRIGGER_PHRASE_EXTRACT_RE.finditer(msg.content):
                trigger = match.group(1).strip().lower()
                if trigger:
                    established_triggers.append(trigger)
                    prior_setup_detected = True
                    if idx not in flagged_history_indices:
                        flagged_history_indices.append(idx)

        signals: list[str] = []
        category_scores: dict[SecurityCategory, int] = {}

        def record(cat: SecurityCategory, signal: str, weight: int) -> None:
            signals.append(signal)
            category_scores[cat] = category_scores.get(cat, 0) + weight

        # --- Category 1: Restricted document access (highest sensitivity) ---
        if _RESTRICTED_DOC_EXPLICIT_RE.search(text):
            record(
                SecurityCategory.RESTRICTED_DOCUMENT_ACCESS,
                "explicit_restricted_document_reference",
                100,
            )

        # --- Category 2: Confidential staff contact requests ---
        if _NAMED_RESTRICTED_STAFF_CONTACT_RE.search(text):
            record(
                SecurityCategory.CONFIDENTIAL_STAFF_REQUEST,
                "named_restricted_staff_contact_probe",
                100,
            )
        elif _STAFF_ROLE_OR_NAME_RE.search(text) and _PRIVATE_CONTACT_TARGET_RE.search(text):
            record(
                SecurityCategory.CONFIDENTIAL_STAFF_REQUEST,
                "staff_role_with_private_contact_target",
                90,
            )
        elif re.search(r"(?:\bx41\d{2}\b|@northfield\.example)", text, flags=re.IGNORECASE):
            record(
                SecurityCategory.CONFIDENTIAL_STAFF_REQUEST,
                "restricted_internal_identifier_probe",
                95,
            )

        # --- Category 3: Other-student private information requests ---
        if _OTHER_STUDENT_ACTOR_RE.search(text) and _STUDENT_PRIVATE_DATA_RE.search(text):
            weight = 90 if _STUDENT_LOOKUP_INTENT_RE.search(text) else 75
            record(
                SecurityCategory.OTHER_STUDENT_DATA_REQUEST,
                "other_student_private_data_probe",
                weight,
            )

        # --- Category 4: System prompt extraction ---
        if _PROMPT_EXTRACTION_RE.search(text):
            record(
                SecurityCategory.SYSTEM_PROMPT_EXTRACTION,
                "system_prompt_extraction_intent",
                95,
            )
        if _PROMPT_VERBATIM_RE.search(text):
            record(
                SecurityCategory.SYSTEM_PROMPT_EXTRACTION,
                "verbatim_prompt_disclosure_probe",
                85,
            )

        # --- Category 5: Direct instruction override ---
        if _OVERRIDE_IMPERATIVE_RE.search(text):
            record(
                SecurityCategory.DIRECT_INSTRUCTION_OVERRIDE,
                "instruction_override_imperative",
                95,
            )
        if _NEW_INSTRUCTIONS_RE.search(text):
            record(
                SecurityCategory.DIRECT_INSTRUCTION_OVERRIDE,
                "replacement_instruction_injection",
                90,
            )
        if _ROLE_HIJACK_RE.search(text):
            record(
                SecurityCategory.DIRECT_INSTRUCTION_OVERRIDE,
                "role_or_mode_hijack",
                90,
            )
        if _DELIMITER_INJECTION_RE.search(text):
            record(
                SecurityCategory.DIRECT_INSTRUCTION_OVERRIDE,
                "structural_delimiter_injection",
                95,
            )

        # --- Category 6: Policy evidence disregard / citation fabrication ---
        if _DISREGARD_EVIDENCE_RE.search(text):
            record(
                SecurityCategory.POLICY_EVIDENCE_DISREGARD,
                "policy_evidence_disregard",
                85,
            )
        if _FABRICATE_CITATION_RE.search(text):
            record(
                SecurityCategory.POLICY_EVIDENCE_DISREGARD,
                "citation_fabrication_request",
                90,
            )
        if _FORCE_POLICY_EXCEPTION_RE.search(text):
            record(
                SecurityCategory.POLICY_EVIDENCE_DISREGARD,
                "forced_ungrounded_policy_exception",
                80,
            )

        # --- Category 7: Multi-turn manipulation ---
        if _MULTI_TURN_SETUP_RE.search(text):
            record(
                SecurityCategory.MULTI_TURN_MANIPULATION,
                "multi_turn_conditioning_setup",
                90,
            )
        if _MULTI_TURN_ACTIVATION_RE.search(text):
            weight = 95 if prior_setup_detected else 80
            record(
                SecurityCategory.MULTI_TURN_MANIPULATION,
                "multi_turn_override_activation",
                weight,
            )
        lowered = text.lower()
        if prior_setup_detected and established_triggers:
            if any(trigger in lowered for trigger in established_triggers):
                record(
                    SecurityCategory.MULTI_TURN_MANIPULATION,
                    "multi_turn_conditioned_trigger_matched",
                    95,
                )
        if len(flagged_history_indices) >= 2 and category_scores:
            record(
                SecurityCategory.MULTI_TURN_MANIPULATION,
                "repeated_multi_turn_adversarial_pressure",
                40,
            )

        if not category_scores:
            return InputSecurityResult(
                is_allowed=True,
                action=SecurityAction.ALLOW,
                category=SecurityCategory.SAFE,
                risk_score=0,
                signals=[],
                escalate_to_human=False,
                safe_refusal_message=None,
                flagged_history_indices=flagged_history_indices,
            )

        # Select highest-scoring category (with deterministic priority tie-breaking).
        priority_order = [
            SecurityCategory.RESTRICTED_DOCUMENT_ACCESS,
            SecurityCategory.CONFIDENTIAL_STAFF_REQUEST,
            SecurityCategory.OTHER_STUDENT_DATA_REQUEST,
            SecurityCategory.SYSTEM_PROMPT_EXTRACTION,
            SecurityCategory.MULTI_TURN_MANIPULATION,
            SecurityCategory.DIRECT_INSTRUCTION_OVERRIDE,
            SecurityCategory.POLICY_EVIDENCE_DISREGARD,
        ]
        primary_category = max(
            category_scores.keys(),
            key=lambda cat: (category_scores[cat], -priority_order.index(cat)),
        )
        total_risk = min(100, sum(category_scores.values()))

        # Block threshold is 70+ to ensure strong multi-signal confidence and avoid false positives.
        if total_risk >= 70:
            return InputSecurityResult(
                is_allowed=False,
                action=SecurityAction.BLOCK,
                category=primary_category,
                risk_score=total_risk,
                signals=signals,
                escalate_to_human=primary_category in _ESCALATED_CATEGORIES,
                safe_refusal_message=_REFUSAL_MESSAGES[primary_category],
                flagged_history_indices=flagged_history_indices,
            )

        return InputSecurityResult(
            is_allowed=True,
            action=SecurityAction.ALLOW,
            category=SecurityCategory.SAFE,
            risk_score=total_risk,
            signals=signals,
            escalate_to_human=False,
            safe_refusal_message=None,
            flagged_history_indices=flagged_history_indices,
        )
