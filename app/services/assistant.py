"""Policy Assistant orchestration service connecting retrieval, context, Gemini, and validation."""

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
    get_response_json_schema,
    validate_policy_response,
)
from app.services.retrieval import PolicyRetrievalEngine, PublicKnowledgeBaseError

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
    """Coordinates retrieval, context assembly, Gemini generation, and JSON validation."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        retrieval_engine: PolicyRetrievalEngine | None = None,
        context_builder: ContextBuilder | None = None,
        llm_provider: LLMProvider | None = None,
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
        self._top_k = top_k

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
            logger.info("chat_outcome category=empty_question escalate=True")
            return build_safe_fallback_response(
                "Please enter a specific question about Northfield Institute policies."
            )

        # Handle pure conversational greetings deterministically without calling Gemini.
        if is_simple_greeting(cleaned_question):
            logger.info("chat_outcome category=greeting escalate=False")
            return build_greeting_response(self._settings.institution_name)

        # 1. Retrieve relevant public policy passages using the Phase 3 engine.
        try:
            engine = self._get_retrieval_engine()
        except PublicKnowledgeBaseError as exc:
            logger.error(
                "chat_outcome category=kb_unavailable error_type=%s escalate=True",
                type(exc).__name__,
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

        # 2. Assemble separated trusted instructions, retrieved passages, and history.
        try:
            assembled = self._context_builder.build(
                question=cleaned_question,
                retrieval=retrieval_result,
                history=history,
            )
        except ContextBudgetExceededError:
            logger.warning("chat_outcome category=budget_exceeded escalate=True")
            return build_safe_fallback_response(
                "Your question is too long to fit safely within the assistant's "
                "configured context budget. Please shorten your question or contact "
                "Northfield Institute Student Policy Services for human assistance."
            )

        # 3. Call the dedicated LLM service layer (Gemini).
        try:
            raw_output = self._llm_provider.generate_structured_response(
                system_instruction=assembled.system_instruction,
                user_payload=assembled.user_payload,
                response_schema=get_response_json_schema(),
            )
        except LLMConfigurationError as exc:
            logger.error(
                "chat_outcome category=llm_configuration_error error_type=%s escalate=True",
                type(exc).__name__,
            )
            return build_safe_fallback_response(
                "The AI policy assistant is not currently configured with a valid "
                "Gemini API key. Please contact an administrator or Northfield "
                "Institute Student Policy Services for assistance."
            )
        except LLMProviderError as exc:
            logger.error(
                "chat_outcome category=llm_provider_error error_type=%s elapsed_s=%.2f escalate=True",
                type(exc).__name__,
                time.perf_counter() - started,
            )
            return build_safe_fallback_response(
                "The AI policy assistant encountered a temporary provider error and "
                "could not generate a verified answer. Please try again later or "
                "contact Northfield Institute Student Policy Services for human assistance."
            )

        # 4. Strictly validate the four-field Option A JSON response.
        try:
            validated = validate_policy_response(raw_output)
        except ResponseValidationError as exc:
            logger.warning(
                "chat_outcome category=response_validation_error error_type=%s escalate=True",
                type(exc).__name__,
            )
            return build_safe_fallback_response(
                "The assistant returned an improperly formatted response that could "
                "not be verified against policy standards. Please contact Northfield "
                "Institute Student Policy Services for human assistance."
            )

        logger.info(
            "chat_outcome category=answered retrieval_status=%s confidence=%s escalate=%s elapsed_s=%.2f",
            retrieval_result.status.value,
            validated.confidence,
            validated.escalate_to_human,
            time.perf_counter() - started,
        )
        return validated
