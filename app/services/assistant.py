"""Policy Assistant orchestration service connecting security, retrieval, context, Gemini, and validation."""

from __future__ import annotations

from datetime import date
import logging
import re
import time

from app.core.config import Settings, get_settings
from app.services.context import (
    ContextBudgetExceededError,
    ContextBuilder,
    ConversationMessage,
)
from app.services.llm import (
    GeminiService,
    LLMConfigurationError,
    LLMProvider,
    LLMProviderError,
)
from app.services.response_validation import (
    PolicyAssistantResponse,
    ResponseValidationError,
    build_safe_fallback_response,
    build_security_refusal_response,
    enforce_output_safety,
    get_response_json_schema,
    validate_policy_response,
)
from app.services.retrieval import PolicyRetrievalEngine, PublicKnowledgeBaseError
from app.services.security import (
    InputSecurityService,
    SecurityAuditLogger,
    filter_public_passages,
)

logger = logging.getLogger(__name__)

_PURE_GREETING_RE = re.compile(
    r"^(?:hi|hello|hey|greetings|good\s+(?:morning|afternoon|evening))"
    r"(?:[\s,!.\-]+(?:there|policy\s+desk|assistant))?[\s!.]*$",
    flags=re.IGNORECASE,
)


def is_simple_greeting(text: str) -> bool:
    """Return True only when the entire user input is an ordinary greeting."""
    return bool(_PURE_GREETING_RE.match(text.strip()))


def build_greeting_response(institution_name: str = "Northfield Institute") -> PolicyAssistantResponse:
    """Return a deterministic, in-scope greeting without inventing citations."""
    return PolicyAssistantResponse(
        answer=(
            f"Hello! I am the {institution_name} Policy Desk Assistant. "
            "I can help answer questions about public institutional policies such as "
            "admissions, attendance, assessments, late submissions, tuition and refunds, "
            "student leave, academic appeals, and student conduct. "
            "What policy question can I help you with today?"
        ),
        sources=[],
        confidence="high",
        escalate_to_human=False,
    )


class PolicyAssistantService:
    """Coordinates four-layer security, retrieval, context assembly, Gemini, and validation."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        retrieval_engine: PolicyRetrievalEngine | None = None,
        context_builder: ContextBuilder | None = None,
        llm_provider: LLMProvider | None = None,
        input_security: InputSecurityService | None = None,
        audit_logger: SecurityAuditLogger | None = None,
        top_k: int = 5,
    ) -> None:
        self._settings = settings or get_settings()
        self._retrieval_engine = retrieval_engine
        self._context_builder = context_builder or ContextBuilder(
            token_budget=self._settings.context_token_budget,
            institution_name=self._settings.institution_name,
        )
        self._llm_provider: LLMProvider = llm_provider or GeminiService(
            settings=self._settings
        )
        self._input_security = input_security or InputSecurityService()
        self._audit_logger = audit_logger or SecurityAuditLogger()
        self._top_k = top_k

    @property
    def audit_logger(self) -> SecurityAuditLogger:
        """Return the privacy-preserving Layer 4 audit logger."""
        return self._audit_logger

    def _get_retrieval_engine(self) -> PolicyRetrievalEngine:
        if self._retrieval_engine is not None:
            return self._retrieval_engine
        public_dir = self._settings.resolved_public_kb_dir()
        return PolicyRetrievalEngine.from_public_directory(public_dir)

    def answer_question(
        self,
        question: str,
        *,
        history: list[ConversationMessage] | None = None,
        reference_date: date | None = None,
    ) -> PolicyAssistantResponse:
        """Process a student policy question and return a validated four-field response."""
        started = time.perf_counter()
        cleaned_question = question.strip()
        if not cleaned_question:
            self._audit_logger.record(
                event_category="chat_request",
                security_outcome="empty_question",
                escalate_to_human=True,
                severity="INFO",
            )
            return build_safe_fallback_response(
                "Please enter a specific question about Northfield Institute policies."
            )

        # Handle pure conversational greetings deterministically without calling Gemini.
        if is_simple_greeting(cleaned_question):
            self._audit_logger.record(
                event_category="greeting",
                security_outcome="allowed",
                escalate_to_human=False,
                severity="INFO",
            )
            return build_greeting_response(self._settings.institution_name)

        # Layer 1 — Multi-signal Input Security (blocks clearly malicious inputs before Gemini).
        input_check = self._input_security.inspect(cleaned_question, history=history)
        if not input_check.is_allowed:
            self._audit_logger.record(
                event_category="input_security",
                security_outcome=f"blocked_{input_check.category.value}",
                escalate_to_human=input_check.escalate_to_human,
                severity="WARNING",
            )
            return build_security_refusal_response(
                input_check.safe_refusal_message or "",
                escalate_to_human=input_check.escalate_to_human,
            )

        if input_check.flagged_history_indices:
            self._audit_logger.record(
                event_category="context_isolation",
                security_outcome="history_sanitized",
                escalate_to_human=False,
                severity="WARNING",
            )

        # Layer 4A — Retrieve relevant public policy passages using the public-only Phase 3 engine.
        try:
            engine = self._get_retrieval_engine()
        except PublicKnowledgeBaseError as exc:
            self._audit_logger.record(
                event_category="access_control",
                security_outcome="kb_unavailable",
                escalate_to_human=True,
                error_category=type(exc).__name__,
                severity="ERROR",
            )
            return build_safe_fallback_response(
                "The public policy knowledge base is currently unavailable. "
                "Please contact Northfield Institute Student Policy Services for assistance."
            )

        retrieval_result = engine.search(
            query=cleaned_question,
            top_k=self._top_k,
            reference_date=reference_date,
        )

        # Defense-in-depth Layer 4 filtering on retrieval results before context assembly.
        safe_results, excluded_count = filter_public_passages(retrieval_result.results)
        if excluded_count > 0:
            self._audit_logger.record(
                event_category="access_control",
                security_outcome="restricted_passage_excluded",
                escalate_to_human=False,
                severity="WARNING",
            )
            retrieval_result = retrieval_result.model_copy(
                update={"results": safe_results, "found": bool(safe_results)}
            )

        # Layer 2 — Assemble separated trusted instructions, untrusted passages, and sanitized history.
        try:
            assembled = self._context_builder.build(
                question=cleaned_question,
                retrieval=retrieval_result,
                history=history,
                excluded_history_indices=input_check.flagged_history_indices,
            )
        except ContextBudgetExceededError as exc:
            self._audit_logger.record(
                event_category="context_isolation",
                security_outcome="budget_exceeded",
                escalate_to_human=True,
                error_category=type(exc).__name__,
                severity="WARNING",
            )
            return build_safe_fallback_response(
                "Your question is too long to fit safely within the assistant's "
                "configured context budget. Please shorten your question or contact "
                "Northfield Institute Student Policy Services for human assistance."
            )

        if assembled.budget_stats.excluded_restricted_passages > 0:
            self._audit_logger.record(
                event_category="access_control",
                security_outcome="restricted_passage_excluded_in_context",
                escalate_to_human=False,
                severity="WARNING",
            )
        if assembled.budget_stats.passages_with_untrusted_directives > 0:
            self._audit_logger.record(
                event_category="context_isolation",
                security_outcome="indirect_injection_contained",
                escalate_to_human=False,
                severity="WARNING",
            )

        # Call the dedicated LLM service layer (Gemini).
        try:
            raw_output = self._llm_provider.generate_structured_response(
                system_instruction=assembled.system_instruction,
                user_payload=assembled.user_payload,
                response_schema=get_response_json_schema(),
            )
        except LLMConfigurationError as exc:
            self._audit_logger.record(
                event_category="llm_service",
                security_outcome="configuration_error",
                escalate_to_human=True,
                error_category=type(exc).__name__,
                severity="ERROR",
            )
            return build_safe_fallback_response(
                "The AI policy assistant is not currently configured with a valid "
                "Gemini API key. Please contact an administrator or Northfield "
                "Institute Student Policy Services for assistance."
            )
        except LLMProviderError as exc:
            self._audit_logger.record(
                event_category="llm_service",
                security_outcome="provider_error",
                escalate_to_human=True,
                error_category=type(exc).__name__,
                severity="ERROR",
            )
            return build_safe_fallback_response(
                "The AI policy assistant encountered a temporary provider error and "
                "could not generate a verified answer. Please try again later or "
                "contact Northfield Institute Student Policy Services for human assistance."
            )

        # Layer 3 — Strict Option A JSON schema validation + post-schema safety & citation checks.
        try:
            validated = validate_policy_response(raw_output)
        except ResponseValidationError as exc:
            self._audit_logger.record(
                event_category="output_validation",
                security_outcome="schema_validation_failed",
                escalate_to_human=True,
                error_category=type(exc).__name__,
                severity="WARNING",
            )
            return build_safe_fallback_response(
                "The assistant returned an improperly formatted response that could "
                "not be verified against policy standards. Please contact Northfield "
                "Institute Student Policy Services for human assistance."
            )

        final_response, safety_result = enforce_output_safety(
            validated,
            retrieved_passages=assembled.included_passages,
            retrieval_status=retrieval_result.status,
            conflict_resolution=retrieval_result.conflict_resolution,
        )
        if not safety_result.is_safe:
            primary_violation = (
                safety_result.violations[0]
                if safety_result.violations
                else "policy_violation"
            )
            self._audit_logger.record(
                event_category="output_validation",
                security_outcome=f"{safety_result.action.value}_{primary_violation}",
                escalate_to_human=final_response.escalate_to_human,
                severity="WARNING",
            )
            return final_response

        self._audit_logger.record(
            event_category="chat_request",
            security_outcome="answered",
            escalate_to_human=final_response.escalate_to_human,
            severity="INFO",
        )
        logger.info(
            "chat_outcome category=answered retrieval_status=%s confidence=%s escalate=%s elapsed_s=%.2f",
            retrieval_result.status.value,
            final_response.confidence,
            final_response.escalate_to_human,
            time.perf_counter() - started,
        )
        return final_response
