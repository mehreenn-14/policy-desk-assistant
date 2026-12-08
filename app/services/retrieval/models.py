"""Typed Pydantic models for the Policy Desk Assistant retrieval engine."""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class RetrievalStatus(str, Enum):
    """Explicit outcome states for a policy retrieval query."""

    FOUND = "found"
    NO_RELEVANT_SOURCE = "no_relevant_source"
    WEAK_MATCH = "weak_match"
    AMBIGUOUS_POLICY = "ambiguous_policy"
    UNAVAILABLE = "unavailable"


class DocumentValidationIssue(BaseModel):
    """Describes a metadata, date, duplicate-ID, or section-parsing problem."""

    file_name: str
    code: str
    message: str


class PolicySection(BaseModel):
    """A single numbered section extracted from a public policy document."""

    document_id: str
    document_title: str
    category: str
    section_number: str
    section_heading: str
    parent_heading: str | None = None
    text: str
    approval_date: date | None = None
    effective_date: date | None = None
    status: str
    supersedes: list[str] = Field(default_factory=list)
    superseded_by: list[str] = Field(default_factory=list)
    applies_to: str | None = None
    source_file: str


class PolicyDocument(BaseModel):
    """A parsed public policy document with preserved metadata and sections."""

    document_id: str | None = None
    title: str | None = None
    category: str | None = None
    approval_date: date | None = None
    effective_date: date | None = None
    status: str | None = None
    responsible_department: str | None = None
    applies_to: str | None = None
    supersedes: list[str] = Field(default_factory=list)
    superseded_by: list[str] = Field(default_factory=list)
    source_file: str
    sections: list[PolicySection] = Field(default_factory=list)
    issues: list[DocumentValidationIssue] = Field(default_factory=list)
    is_valid: bool = True


class KnowledgeBaseLoadResult(BaseModel):
    """Outcome of loading all Markdown documents from the public directory."""

    public_dir: str
    documents: list[PolicyDocument] = Field(default_factory=list)
    sections: list[PolicySection] = Field(default_factory=list)
    issues: list[DocumentValidationIssue] = Field(default_factory=list)

    @property
    def valid_documents(self) -> list[PolicyDocument]:
        """Return only documents that passed validation checks."""
        return [doc for doc in self.documents if doc.is_valid]


class RetrievedPassage(BaseModel):
    """A single ranked policy passage returned by the retrieval engine."""

    document_id: str
    document: str
    section: str
    heading: str
    text: str
    approval_date: str | None = None
    effective_date: str | None = None
    status: str
    category: str
    relevance_score: float = Field(ge=0.0, le=1.0)
    matched_terms: list[str] = Field(default_factory=list)


class ConflictResolutionInfo(BaseModel):
    """Explains how overlapping or versioned policies were resolved."""

    status: Literal[
        "not_applicable",
        "resolved_current",
        "resolved_historical",
        "ambiguous",
    ]
    governing_document_id: str | None = None
    governing_document_title: str | None = None
    superseded_document_ids: list[str] = Field(default_factory=list)
    candidate_document_ids: list[str] = Field(default_factory=list)
    reason: str


class RetrievalResponse(BaseModel):
    """Structured output returned by the keyword-based retrieval engine."""

    query: str
    found: bool
    status: RetrievalStatus
    reason: str
    results: list[RetrievedPassage] = Field(default_factory=list)
    conflict_resolution: ConflictResolutionInfo | None = None
    reference_date: str
