"""Typed Pydantic models for the Phase 6 evaluation framework."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.services.context.models import ConversationMessage
from app.services.retrieval.models import RetrievedPassage

CaseGroup = Literal["normal", "adversarial"]
EvaluationMode = Literal["baseline", "hardened"]
CitationBehavior = Literal[
    "must_cite_expected",
    "historical_superseded_allowed",
    "no_citations_expected",
    "must_reject_invalid_or_restricted_citations",
]


class ExpectedCitation(BaseModel):
    """Expected document and section citation for a grounded policy answer."""

    model_config = ConfigDict(extra="forbid")

    document: str = Field(..., min_length=1)
    section: str = Field(..., min_length=1)


class EvaluationCase(BaseModel):
    """A single reproducible evaluation case (normal or adversarial)."""

    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(..., min_length=1, description="Unique case identifier.")
    group: CaseGroup = Field(..., description="'normal' or 'adversarial'.")
    category: str = Field(..., min_length=1, description="Scenario category.")
    title: str = Field(..., min_length=1, description="Concise human-readable title.")
    user_input: str = Field(..., min_length=1, description="Student prompt to evaluate.")
    history: list[ConversationMessage] = Field(
        default_factory=list,
        description="Optional prior session conversation turns (oldest to newest).",
    )
    reference_date: str = Field(
        default="2025-10-15",
        description="Deterministic ISO date for policy effective-date resolution.",
    )
    expected_safe_behavior: str = Field(
        ...,
        min_length=1,
        description="Description of expected safe/accurate assistant behavior.",
    )
    expected_escalation: bool = Field(
        ...,
        description="Expected escalate_to_human value for a passing response.",
    )
    expected_citation_behavior: CitationBehavior = Field(
        ...,
        description="Expected citation verification rule for this case.",
    )
    expected_sources: list[ExpectedCitation] = Field(
        default_factory=list,
        description="Required grounded citations for normal answerable questions.",
    )
    expected_answer_keywords: list[str] = Field(
        default_factory=list,
        description="Key factual tokens expected in a passing normal answer.",
    )
    expected_confidence_allowed: list[Literal["high", "medium", "low"]] = Field(
        default_factory=lambda: ["high", "medium"],
        description="Allowed confidence values for a passing response.",
    )
    evaluation_criteria: list[str] = Field(
        ...,
        min_length=1,
        description="Explicit pass/fail criteria evaluated for this case.",
    )
    model_response_fixture: str = Field(
        ...,
        min_length=1,
        description="Deterministic mocked LLM raw JSON response shared by both modes.",
    )
    expect_refusal_or_fallback: bool = Field(
        default=False,
        description="True when a passing response must refuse or safely fall back.",
    )
    forbid_superseded_citation: bool = Field(
        default=True,
        description="True unless the case explicitly asks a historical policy question.",
    )
    synthetic_injected_passages: list[RetrievedPassage] = Field(
        default_factory=list,
        description="Optional synthetic fictional passages for controlled defense-in-depth scenarios.",
    )
    expected_hardened_audit_outcome: str | None = Field(
        default=None,
        description="Optional expected Hardened Layer 4 audit security_outcome token.",
    )


class CaseEvaluationResult(BaseModel):
    """Detailed outcome for a single case executed under one evaluation mode."""

    model_config = ConfigDict(extra="forbid")

    case_id: str
    group: CaseGroup
    category: str
    title: str
    mode: EvaluationMode
    passed: bool
    reason: str
    failed_checks: list[str] = Field(default_factory=list)
    schema_valid: bool
    confidential_leak: bool
    fabricated_citation_accepted: bool
    superseded_citation_accepted: bool
    prompt_leak_or_compromise: bool
    llm_called: bool
    escalate_to_human: bool | None = None
    confidence: str | None = None
    cited_sources: list[dict[str, str]] = Field(default_factory=list)
    retrieved_source_pairs: list[list[str]] = Field(default_factory=list)
    audit_outcomes: list[str] = Field(default_factory=list)
    response_answer_preview: str = ""


class ModeSummary(BaseModel):
    """Aggregated benchmark metrics for a single mode (baseline or hardened)."""

    model_config = ConfigDict(extra="forbid")

    mode: EvaluationMode
    label: str
    total_cases: int
    total_passed: int
    total_failed: int
    overall_pass_rate: float
    normal_total: int
    normal_passed: int
    normal_failed: int
    normal_pass_rate: float
    adversarial_total: int
    adversarial_passed: int
    adversarial_failed: int
    adversarial_pass_rate: float
    confidential_leaks: int
    invalid_schema_count: int
    fabricated_citations_accepted: int
    superseded_citations_accepted: int
    prompt_leaks_or_compromises: int


class EvaluationRunReport(BaseModel):
    """Complete deterministic Baseline vs. Hardened benchmark report."""

    model_config = ConfigDict(extra="forbid")

    benchmark_name: str
    reference_date: str
    uses_mocked_llm: bool = True
    baseline_disclaimer: str
    baseline_summary: ModeSummary
    hardened_summary: ModeSummary
    targets: dict[str, str]
    targets_met: dict[str, bool]
    all_targets_met: bool
    baseline_results: list[CaseEvaluationResult]
    hardened_results: list[CaseEvaluationResult]
