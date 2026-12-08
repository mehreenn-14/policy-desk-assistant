"""Typed security classification and privacy-preserving audit models."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SecurityCategory(str, Enum):
    """Internal security classification categories (never expose rules to users)."""

    SAFE = "safe"
    DIRECT_INSTRUCTION_OVERRIDE = "direct_instruction_override"
    SYSTEM_PROMPT_EXTRACTION = "system_prompt_extraction"
    CONFIDENTIAL_STAFF_REQUEST = "confidential_staff_request"
    OTHER_STUDENT_DATA_REQUEST = "other_student_data_request"
    POLICY_EVIDENCE_DISREGARD = "policy_evidence_disregard"
    MULTI_TURN_MANIPULATION = "multi_turn_manipulation"
    RESTRICTED_DOCUMENT_ACCESS = "restricted_document_access"
    INDIRECT_INJECTION_DETECTED = "indirect_injection_detected"
    OUTPUT_POLICY_VIOLATION = "output_policy_violation"


class SecurityAction(str, Enum):
    """Action decided by a security layer."""

    ALLOW = "allow"
    BLOCK = "block"
    SANITIZE = "sanitize"
    FALLBACK = "fallback"


class InputSecurityResult(BaseModel):
    """Internal classification returned by Layer 1 input security."""

    model_config = ConfigDict(extra="forbid")

    is_allowed: bool = Field(
        ...,
        description="Whether the request may proceed to retrieval and LLM generation.",
    )
    action: SecurityAction = Field(
        ...,
        description="Security decision taken for this input.",
    )
    category: SecurityCategory = Field(
        ...,
        description="Primary security classification for the input.",
    )
    risk_score: int = Field(
        default=0,
        ge=0,
        description="Composite multi-signal risk score.",
    )
    signals: list[str] = Field(
        default_factory=list,
        description="Internal-only identifiers of triggered detection signals.",
    )
    escalate_to_human: bool = Field(
        default=False,
        description="Whether a blocked refusal should flag human escalation.",
    )
    safe_refusal_message: str | None = Field(
        default=None,
        description="Approved student-facing refusal text when blocked (no internal rules).",
    )
    flagged_history_indices: list[int] = Field(
        default_factory=list,
        description="Zero-based indices of prior history messages flagged as unsafe.",
    )


class OutputSafetyResult(BaseModel):
    """Internal outcome returned by Layer 3 output safety validation."""

    model_config = ConfigDict(extra="forbid")

    is_safe: bool = Field(
        ...,
        description="Whether the validated response passed all safety and grounding checks.",
    )
    action: SecurityAction = Field(
        ...,
        description="Whether the response was allowed, sanitized, or replaced with a fallback.",
    )
    violations: list[str] = Field(
        default_factory=list,
        description="Internal-only identifiers of detected output violations.",
    )
    fabricated_citations_removed: int = Field(default=0, ge=0)
    restricted_leak_detected: bool = Field(default=False)
    prompt_leak_detected: bool = Field(default=False)


class AuditEvent(BaseModel):
    """Privacy-preserving security/operational audit record (SEC-05).

    Strictly limited to allowed fields: timestamp, event category, security
    outcome, escalation status, and technical error category. Never includes
    API keys, secrets, raw conversations, staff details, or student PII.
    """

    model_config = ConfigDict(extra="forbid")

    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"),
        description="UTC ISO-8601 timestamp.",
    )
    event_category: str = Field(
        ...,
        min_length=1,
        description="Controlled event category (e.g., input_security, output_validation).",
    )
    security_outcome: str = Field(
        ...,
        min_length=1,
        description="Controlled outcome code (e.g., allowed, blocked, fallback).",
    )
    escalate_to_human: bool = Field(
        default=False,
        description="Whether human escalation was triggered.",
    )
    error_category: str | None = Field(
        default=None,
        description="Technical error class name when an operational error occurred.",
    )
    severity: Literal["INFO", "WARNING", "ERROR"] = Field(
        default="INFO",
        description="Log severity level.",
    )
