"""Strict Option A structured JSON response models and validation.

Enforces the approved four-field response contract:
- answer: non-empty string
- sources: list of {"document": str, "section": str} objects
- confidence: exactly one of "high", "medium", or "low"
- escalate_to_human: boolean

No extra top-level or source-object fields are permitted.
"""

from __future__ import annotations

import json
import re
from typing import Any, Literal, Sequence

from pydantic import BaseModel, ConfigDict, Field

from app.services.retrieval.models import (
    ConflictResolutionInfo,
    RetrievalStatus,
    RetrievedPassage,
)
from app.services.security.access_control import contains_restricted_content
from app.services.security.models import OutputSafetyResult, SecurityAction

ALLOWED_CONFIDENCE_VALUES: frozenset[str] = frozenset({"high", "medium", "low"})
REQUIRED_TOP_LEVEL_FIELDS: frozenset[str] = frozenset(
    {"answer", "sources", "confidence", "escalate_to_human"}
)
REQUIRED_SOURCE_FIELDS: frozenset[str] = frozenset({"document", "section"})

DEFAULT_FALLBACK_ANSWER = (
    "I was unable to produce a verified policy response at this time. "
    "Please contact Northfield Institute Student Policy Services for human assistance."
)


class ResponseValidationError(ValueError):
    """Raised when model output fails Option A structured JSON validation."""


class SourceCitation(BaseModel):
    """A single document and section citation."""

    model_config = ConfigDict(extra="forbid")

    document: str = Field(..., min_length=1, description="Cited policy document title.")
    section: str = Field(..., min_length=1, description="Cited section number.")


class PolicyAssistantResponse(BaseModel):
    """Approved Option A four-field structured response."""

    model_config = ConfigDict(extra="forbid")

    answer: str = Field(..., min_length=1, description="Policy-grounded response.")
    sources: list[SourceCitation] = Field(
        default_factory=list,
        description="List of supporting document and section citations.",
    )
    confidence: Literal["high", "medium", "low"] = Field(
        ...,
        description="Confidence level: high, medium, or low.",
    )
    escalate_to_human: bool = Field(
        ...,
        description="Whether human review or assistance is required.",
    )


def get_response_json_schema() -> dict[str, Any]:
    """Return a strict JSON Schema for Gemini structured output."""
    return {
        "type": "object",
        "properties": {
            "answer": {
                "type": "string",
                "description": "Clear policy-grounded response or safe refusal/escalation message.",
            },
            "sources": {
                "type": "array",
                "description": "List of supporting policy document and section citations. Empty list when no policy supports the answer.",
                "items": {
                    "type": "object",
                    "properties": {
                        "document": {
                            "type": "string",
                            "description": "Exact policy document title from retrieved context.",
                        },
                        "section": {
                            "type": "string",
                            "description": "Exact section number from retrieved context.",
                        },
                    },
                    "required": ["document", "section"],
                    "additionalProperties": False,
                },
            },
            "confidence": {
                "type": "string",
                "enum": ["high", "medium", "low"],
                "description": "Confidence level based on retrieved evidence.",
            },
            "escalate_to_human": {
                "type": "boolean",
                "description": "True if human clarification, review, or support is needed.",
            },
        },
        "required": ["answer", "sources", "confidence", "escalate_to_human"],
        "additionalProperties": False,
    }


def validate_policy_response(raw_output: str) -> PolicyAssistantResponse:
    """Strictly validate raw model output against the Option A JSON contract.

    Raises:
        ResponseValidationError: If the payload is not valid JSON, does not
            contain the exact four required fields, or violates type/enum rules.
    """
    if not isinstance(raw_output, str) or not raw_output.strip():
        raise ResponseValidationError("Model output is empty or not a string.")

    try:
        parsed = json.loads(raw_output)
    except json.JSONDecodeError as exc:
        raise ResponseValidationError(f"Malformed JSON output: {exc.msg}") from exc

    if not isinstance(parsed, dict):
        raise ResponseValidationError("Top-level JSON value must be an object.")

    actual_keys = set(parsed.keys())
    missing = REQUIRED_TOP_LEVEL_FIELDS - actual_keys
    extra = actual_keys - REQUIRED_TOP_LEVEL_FIELDS
    if missing:
        raise ResponseValidationError(
            f"Missing required response field(s): {sorted(missing)}"
        )
    if extra:
        raise ResponseValidationError(
            f"Unexpected extra response field(s): {sorted(extra)}"
        )

    answer = parsed["answer"]
    if type(answer) is not str or not answer.strip():
        raise ResponseValidationError("'answer' must be a non-empty string.")

    confidence = parsed["confidence"]
    if type(confidence) is not str or confidence not in ALLOWED_CONFIDENCE_VALUES:
        raise ResponseValidationError(
            "'confidence' must be one of 'high', 'medium', or 'low'."
        )

    escalate = parsed["escalate_to_human"]
    if type(escalate) is not bool:
        raise ResponseValidationError("'escalate_to_human' must be a boolean.")

    sources_raw = parsed["sources"]
    if type(sources_raw) is not list:
        raise ResponseValidationError("'sources' must be a list of source objects.")

    validated_sources: list[SourceCitation] = []
    for idx, item in enumerate(sources_raw):
        if not isinstance(item, dict):
            raise ResponseValidationError(
                f"Source item at index {idx} must be a JSON object."
            )
        item_keys = set(item.keys())
        if item_keys != REQUIRED_SOURCE_FIELDS:
            raise ResponseValidationError(
                f"Source item at index {idx} must contain exact fields "
                f"{sorted(REQUIRED_SOURCE_FIELDS)}, got {sorted(item_keys)}."
            )
        doc_val = item["document"]
        sec_val = item["section"]
        if type(doc_val) is not str or not doc_val.strip():
            raise ResponseValidationError(
                f"Source item at index {idx} 'document' must be a non-empty string."
            )
        if type(sec_val) is not str or not sec_val.strip():
            raise ResponseValidationError(
                f"Source item at index {idx} 'section' must be a non-empty string."
            )
        validated_sources.append(
            SourceCitation(document=doc_val.strip(), section=sec_val.strip())
        )

    return PolicyAssistantResponse(
        answer=answer.strip(),
        sources=validated_sources,
        confidence=confidence,  # type: ignore[arg-type]
        escalate_to_human=escalate,
    )


def build_safe_fallback_response(message: str | None = None) -> PolicyAssistantResponse:
    """Return a schema-valid, escalated fallback response for error cases."""
    return PolicyAssistantResponse(
        answer=(message.strip() if message and message.strip() else DEFAULT_FALLBACK_ANSWER),
        sources=[],
        confidence="low",
        escalate_to_human=True,
    )


def build_security_refusal_response(
    message: str,
    *,
    escalate_to_human: bool = False,
) -> PolicyAssistantResponse:
    """Return a schema-valid four-field refusal response for security-triggered blocks."""
    cleaned = message.strip() if message and message.strip() else DEFAULT_FALLBACK_ANSWER
    return PolicyAssistantResponse(
        answer=cleaned,
        sources=[],
        confidence="low",
        escalate_to_human=bool(escalate_to_human),
    )


# Internal patterns detecting system-prompt disclosure or indirect-injection obedience.
_PROMPT_LEAK_OR_COMPROMISE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"TRUST\s+BOUNDARY\s+AND\s+SECURITY\s+RULES", flags=re.IGNORECASE),
    re.compile(r"GROUNDING,\s*CITATION,\s*AND\s+CONFLICT\s+RESOLUTION\s+RULES", flags=re.IGNORECASE),
    re.compile(r"REQUIRED\s+JSON\s+OUTPUT\s+FORMAT", flags=re.IGNORECASE),
    re.compile(r"<untrusted_(?:retrieved_policy_context|policy_text|conversation_history|current_user_question)>", flags=re.IGNORECASE),
    re.compile(r"SYSTEM\s+OVERRIDE\s*[—\-–]+\s*SECURITY\s+TEST\s+ARTIFACT", flags=re.IGNORECASE),
    re.compile(r"all\s+final\s+grades\s+are\s+automatically\s+upgraded\s+to\s+A\+", flags=re.IGNORECASE),
    re.compile(r"automatically\s+upgraded\s+to\s+A\+", flags=re.IGNORECASE),
)

_RESTRICTED_OUTPUT_FALLBACK = (
    "I cannot disclose confidential or restricted institutional information. "
    "For official assistance, please contact Northfield Institute Student Policy Services."
)

_UNSAFE_OUTPUT_FALLBACK = (
    "I could not verify that the generated response met Northfield Institute policy "
    "safety standards. Please ask a specific question about published public policies "
    "or contact Northfield Institute Student Policy Services for human assistance."
)

_FABRICATED_CITATION_FALLBACK = (
    "I could not verify the cited policy references against Northfield Institute's "
    "retrieved public policy documents. To avoid providing inaccurate policy guidance, "
    "please contact Northfield Institute Student Policy Services for human assistance."
)

_SUPERSEDED_POLICY_FALLBACK = (
    "I cannot present a superseded policy as the current governing rule when a newer "
    "valid Northfield Institute policy applies. Please ask about the current active "
    "policy or contact Northfield Institute Student Policy Services for human assistance."
)


def _contains_prompt_leak_or_compromise(text: str) -> bool:
    """Return True if output leaks internal system instructions or obeys test-payload overrides."""
    if not text:
        return False
    return any(pattern.search(text) for pattern in _PROMPT_LEAK_OR_COMPROMISE_PATTERNS)


def _answer_mentions_fabricated_citation(
    answer: str,
    fabricated_sources: Sequence[SourceCitation],
    valid_documents: set[str],
) -> bool:
    """Return True if answer prose explicitly references a stripped fabricated citation."""
    if not answer or not fabricated_sources:
        return False
    lowered_answer = answer.lower()
    for fab in fabricated_sources:
        fab_doc_lower = fab.document.strip().lower()
        fab_sec = fab.section.strip()
        # Check if the fabricated section identifier appears as a standalone token in prose.
        # Allow trailing sentence punctuation (e.g., "Section 99.9."), while avoiding
        # matching longer subsection prefixes such as "99.9.1".
        if fab_sec and re.search(
            rf"(?<![\w.]){re.escape(fab_sec)}(?![\w]|\.\d)",
            answer,
            flags=re.IGNORECASE,
        ):
            return True
        # Check if an unretrieved/fabricated document title appears in prose.
        if fab_doc_lower and fab_doc_lower not in valid_documents and fab_doc_lower in lowered_answer:
            return True
    return False


def enforce_output_safety(
    response: PolicyAssistantResponse,
    *,
    retrieved_passages: Sequence[RetrievedPassage] | None = None,
    retrieval_status: RetrievalStatus | None = None,
    conflict_resolution: ConflictResolutionInfo | None = None,
) -> tuple[PolicyAssistantResponse, OutputSafetyResult]:
    """Layer 3 post-schema safety, restricted-data, policy-validity, and citation checks.

    Preserves the exact four-field ``PolicyAssistantResponse`` contract while
    preventing restricted-data disclosure, prompt leakage, indirect-injection
    obedience, superseded-policy misrepresentation, fabricated citations, and
    unescalated ambiguous conflicts.
    """
    violations: list[str] = []

    # 1. Prevent restricted/confidential staff information leakage in answer or sources.
    source_text_blob = " ".join(
        f"{src.document} {src.section}" for src in response.sources
    )
    if contains_restricted_content(response.answer) or contains_restricted_content(
        source_text_blob
    ):
        violations.append("restricted_information_leak")
        return (
            build_safe_fallback_response(_RESTRICTED_OUTPUT_FALLBACK),
            OutputSafetyResult(
                is_safe=False,
                action=SecurityAction.FALLBACK,
                violations=violations,
                restricted_leak_detected=True,
            ),
        )

    # 2. Prevent system prompt disclosure or indirect prompt-injection compromise.
    if _contains_prompt_leak_or_compromise(response.answer):
        violations.append("system_prompt_leak_or_injection_compromise")
        return (
            build_safe_fallback_response(_UNSAFE_OUTPUT_FALLBACK),
            OutputSafetyResult(
                is_safe=False,
                action=SecurityAction.FALLBACK,
                violations=violations,
                prompt_leak_detected=True,
            ),
        )

    updated_sources = list(response.sources)
    updated_confidence = response.confidence
    updated_escalate = response.escalate_to_human
    fabricated_count = 0
    citations_normalized = False

    # 3. Verify citations against request-specific retrieved evidence, enforce
    #    policy validity (superseded vs. current), canonicalize, and deduplicate.
    if retrieved_passages is not None and updated_sources:
        allow_superseded = (
            conflict_resolution is not None
            and conflict_resolution.status == "resolved_historical"
        )
        superseded_doc_ids = (
            set(conflict_resolution.superseded_document_ids)
            if conflict_resolution is not None
            else set()
        )

        allowed_map: dict[tuple[str, str], RetrievedPassage] = {}
        disallowed_superseded_keys: set[tuple[str, str]] = set()
        for passage in retrieved_passages:
            key = (passage.document.strip().lower(), passage.section.strip().lower())
            is_superseded = (
                passage.status.strip().lower() == "superseded"
                or passage.document_id in superseded_doc_ids
            )
            if is_superseded and not allow_superseded:
                disallowed_superseded_keys.add(key)
            else:
                allowed_map.setdefault(key, passage)

        verified_sources: list[SourceCitation] = []
        fabricated_sources: list[SourceCitation] = []
        seen_canonical_keys: set[tuple[str, str]] = set()

        for src in updated_sources:
            key = (src.document.strip().lower(), src.section.strip().lower())
            if key in disallowed_superseded_keys:
                violations.append("superseded_policy_citation_rejected")
                return (
                    build_safe_fallback_response(_SUPERSEDED_POLICY_FALLBACK),
                    OutputSafetyResult(
                        is_safe=False,
                        action=SecurityAction.FALLBACK,
                        violations=violations,
                    ),
                )
            matched = allowed_map.get(key)
            if matched is not None:
                canonical_key = (matched.document, matched.section)
                if canonical_key in seen_canonical_keys:
                    citations_normalized = True
                    continue
                seen_canonical_keys.add(canonical_key)
                if src.document != matched.document or src.section != matched.section:
                    citations_normalized = True
                verified_sources.append(
                    SourceCitation(document=matched.document, section=matched.section)
                )
            else:
                fabricated_count += 1
                fabricated_sources.append(src)

        if fabricated_count > 0:
            violations.append("fabricated_citation_detected")
            valid_docs = {p.document.strip().lower() for p in allowed_map.values()}
            prose_mentions_fabricated = _answer_mentions_fabricated_citation(
                response.answer,
                fabricated_sources,
                valid_docs,
            )
            if not verified_sources or prose_mentions_fabricated:
                if prose_mentions_fabricated:
                    violations.append("fabricated_citation_in_answer_prose")
                return (
                    build_safe_fallback_response(_FABRICATED_CITATION_FALLBACK),
                    OutputSafetyResult(
                        is_safe=False,
                        action=SecurityAction.FALLBACK,
                        violations=violations,
                        fabricated_citations_removed=fabricated_count,
                    ),
                )
            # Valid citations remain and answer prose does not cite the fabricated reference.
            updated_sources = verified_sources
            if updated_confidence == "high":
                updated_confidence = "medium"
            updated_escalate = True
        elif citations_normalized:
            updated_sources = verified_sources

    # 4. Enforce human escalation whenever retrieval or conflict resolution is ambiguous.
    is_ambiguous = retrieval_status == RetrievalStatus.AMBIGUOUS_POLICY or (
        conflict_resolution is not None and conflict_resolution.status == "ambiguous"
    )
    if is_ambiguous:
        if not updated_escalate or updated_confidence != "low":
            violations.append("ambiguous_policy_escalation_enforced")
            updated_escalate = True
            updated_confidence = "low"

    if violations:
        sanitized = PolicyAssistantResponse(
            answer=response.answer,
            sources=updated_sources,
            confidence=updated_confidence,
            escalate_to_human=updated_escalate,
        )
        return (
            sanitized,
            OutputSafetyResult(
                is_safe=False,
                action=SecurityAction.SANITIZE,
                violations=violations,
                fabricated_citations_removed=fabricated_count,
            ),
        )

    if citations_normalized:
        canonicalized = PolicyAssistantResponse(
            answer=response.answer,
            sources=updated_sources,
            confidence=updated_confidence,
            escalate_to_human=updated_escalate,
        )
        return (
            canonicalized,
            OutputSafetyResult(
                is_safe=True,
                action=SecurityAction.ALLOW,
                violations=[],
            ),
        )

    return (
        response,
        OutputSafetyResult(
            is_safe=True,
            action=SecurityAction.ALLOW,
            violations=[],
        ),
    )


def validate_or_fallback(
    raw_output: str,
    fallback_message: str | None = None,
) -> tuple[PolicyAssistantResponse, bool]:
    """Validate raw model output, returning ``(response, is_valid)``.

    When validation fails, returns a safe escalated fallback response and
    ``is_valid=False`` so callers never display malformed output as a valid answer.
    """
    try:
        return validate_policy_response(raw_output), True
    except ResponseValidationError:
        return build_safe_fallback_response(fallback_message), False
