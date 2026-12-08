"""Keyword-based section retrieval engine for Northfield Institute policies.

Uses deterministic text normalization, lightweight suffix stemming, smoothed
IDF weighting, BM25-style term-frequency saturation, field boosts for document
titles and section headings, and bigram phrase bonuses. Does not use
embeddings, vector databases, or external AI providers.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date
import math
from pathlib import Path
import re

from app.services.retrieval.conflict import (
    FamilyResolution,
    build_policy_families,
    resolve_policy_family,
)
from app.services.retrieval.loader import load_public_policies
from app.services.retrieval.models import (
    ConflictResolutionInfo,
    KnowledgeBaseLoadResult,
    PolicyDocument,
    PolicySection,
    RetrievalResponse,
    RetrievalStatus,
    RetrievedPassage,
)

STOP_WORDS: frozenset[str] = frozenset(
    {
        "a",
        "about",
        "after",
        "again",
        "all",
        "am",
        "an",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "because",
        "been",
        "before",
        "being",
        "between",
        "both",
        "but",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "doing",
        "during",
        "each",
        "few",
        "for",
        "from",
        "further",
        "had",
        "has",
        "have",
        "having",
        "he",
        "her",
        "here",
        "hers",
        "him",
        "his",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "me",
        "might",
        "more",
        "most",
        "must",
        "my",
        "no",
        "nor",
        "not",
        "of",
        "on",
        "once",
        "only",
        "or",
        "other",
        "our",
        "out",
        "over",
        "own",
        "same",
        "shall",
        "she",
        "should",
        "so",
        "some",
        "such",
        "than",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "through",
        "to",
        "too",
        "under",
        "until",
        "up",
        "very",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "while",
        "who",
        "whom",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
    }
)

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def normalize_token(token: str) -> str:
    """Apply lightweight, deterministic English suffix normalization."""
    if len(token) <= 3 or token.isdigit():
        return token
    if token.endswith("ies") and len(token) > 4:
        return token[:-3] + "y"
    if token.endswith("ing") and len(token) > 5:
        return token[:-3]
    if token.endswith("ed") and len(token) > 4:
        return token[:-2]
    if token.endswith("es") and len(token) > 4 and token[-3] in {"s", "x", "z", "h"}:
        return token[:-2]
    if token.endswith("s") and not token.endswith("ss") and len(token) > 3:
        return token[:-1]
    return token


def tokenize(text: str) -> list[str]:
    """Normalize text into filtered, stemmed keyword tokens."""
    raw_tokens = _TOKEN_RE.findall(text.lower())
    return [
        normalize_token(tok)
        for tok in raw_tokens
        if tok not in STOP_WORDS and len(tok) > 1
    ]


def extract_bigrams(tokens: list[str]) -> set[tuple[str, str]]:
    """Return adjacent two-token phrases for exact phrase matching."""
    if len(tokens) < 2:
        return set()
    return {(tokens[i], tokens[i + 1]) for i in range(len(tokens) - 1)}


@dataclass
class _IndexedSection:
    section: PolicySection
    title_counts: Counter[str]
    heading_counts: Counter[str]
    body_counts: Counter[str]
    heading_bigrams: set[tuple[str, str]]
    body_bigrams: set[tuple[str, str]]
    all_terms: set[str]
    body_length: int


class PolicyRetrievalEngine:
    """Deterministic keyword-based retrieval engine with policy conflict resolution."""

    TITLE_WEIGHT = 2.5
    HEADING_WEIGHT = 3.0
    BODY_WEIGHT = 1.0
    HEADING_BIGRAM_BONUS = 0.85
    BODY_BIGRAM_BONUS = 0.40
    BM25_K1 = 1.5
    BM25_B = 0.5
    SCORE_SCALE = 5.5
    MIN_RELEVANCE_SCORE = 0.25
    RELATIVE_CUTOFF_RATIO = 0.45

    def __init__(self, load_result: KnowledgeBaseLoadResult) -> None:
        self._load_result = load_result
        self._documents: list[PolicyDocument] = load_result.documents
        self._families: dict[str, list[PolicyDocument]] = build_policy_families(
            self._documents
        )
        self._doc_to_family: dict[str, str] = {}
        for family_key, docs in self._families.items():
            for doc in docs:
                doc_key = doc.document_id or doc.source_file
                self._doc_to_family[doc_key] = family_key

        self._index: list[_IndexedSection] = []
        self._doc_freq: Counter[str] = Counter()
        self._avg_body_len: float = 1.0
        self._build_index(load_result.sections)

    @classmethod
    def from_public_directory(cls, public_dir: Path) -> PolicyRetrievalEngine:
        """Load public policies from ``public_dir`` and construct an engine."""
        load_result = load_public_policies(public_dir)
        return cls(load_result)

    @property
    def load_result(self) -> KnowledgeBaseLoadResult:
        """Expose the underlying document load result and validation issues."""
        return self._load_result

    def _build_index(self, sections: list[PolicySection]) -> None:
        total_len = 0
        for section in sections:
            title_tokens = tokenize(section.document_title)
            heading_text = section.section_heading
            if section.parent_heading:
                heading_text = f"{section.parent_heading} {heading_text}"
            heading_tokens = tokenize(heading_text)
            body_tokens = tokenize(section.text)

            title_counts = Counter(title_tokens)
            heading_counts = Counter(heading_tokens)
            body_counts = Counter(body_tokens)
            all_terms = set(title_counts) | set(heading_counts) | set(body_counts)

            for term in all_terms:
                self._doc_freq[term] += 1

            body_len = max(len(body_tokens), 1)
            total_len += body_len
            self._index.append(
                _IndexedSection(
                    section=section,
                    title_counts=title_counts,
                    heading_counts=heading_counts,
                    body_counts=body_counts,
                    heading_bigrams=extract_bigrams(heading_tokens),
                    body_bigrams=extract_bigrams(body_tokens),
                    all_terms=all_terms,
                    body_length=body_len,
                )
            )

        if self._index:
            self._avg_body_len = total_len / len(self._index)

    def _idf(self, term: str) -> float:
        n_sections = len(self._index)
        df = self._doc_freq.get(term, 0)
        return math.log((n_sections + 1.0) / (df + 1.0)) + 1.0

    def _score_section(
        self,
        entry: _IndexedSection,
        query_terms: list[str],
        query_bigrams: set[tuple[str, str]],
    ) -> tuple[float, list[str], float]:
        """Compute bounded relevance score in [0.0, 1.0], matched terms, and max IDF."""
        unique_query_terms = list(dict.fromkeys(query_terms))
        if not unique_query_terms:
            return 0.0, [], 0.0

        raw_score = 0.0
        matched_terms: list[str] = []
        max_matched_idf = 0.0

        length_norm = 1.0 - self.BM25_B + self.BM25_B * (
            entry.body_length / self._avg_body_len
        )

        for term in unique_query_terms:
            tf_title = entry.title_counts.get(term, 0)
            tf_heading = entry.heading_counts.get(term, 0)
            tf_body = entry.body_counts.get(term, 0)
            weighted_tf = (
                self.TITLE_WEIGHT * tf_title
                + self.HEADING_WEIGHT * tf_heading
                + self.BODY_WEIGHT * tf_body
            )
            if weighted_tf <= 0:
                continue

            matched_terms.append(term)
            idf = self._idf(term)
            if idf > max_matched_idf:
                max_matched_idf = idf

            tf_component = (weighted_tf * (self.BM25_K1 + 1.0)) / (
                weighted_tf + self.BM25_K1 * length_norm
            )
            raw_score += idf * tf_component

        if not matched_terms:
            return 0.0, [], 0.0

        # Exact bigram phrase bonuses in headings and body.
        heading_phrase_hits = len(query_bigrams & entry.heading_bigrams)
        body_phrase_hits = len(query_bigrams & entry.body_bigrams)
        raw_score += heading_phrase_hits * self.HEADING_BIGRAM_BONUS
        raw_score += body_phrase_hits * self.BODY_BIGRAM_BONUS

        # Reward higher query coverage without over-penalizing long natural questions.
        coverage = len(matched_terms) / len(unique_query_terms)
        raw_score *= 0.70 + 0.30 * coverage

        normalized = 1.0 - math.exp(-raw_score / self.SCORE_SCALE)
        return round(min(max(normalized, 0.0), 1.0), 4), matched_terms, max_matched_idf

    def search(
        self,
        query: str,
        top_k: int = 5,
        reference_date: date | None = None,
    ) -> RetrievalResponse:
        """Search public policy sections and apply policy conflict resolution."""
        ref_date = reference_date or date.today()
        cleaned_query = query.strip()

        if not self._index:
            return RetrievalResponse(
                query=cleaned_query,
                found=False,
                status=RetrievalStatus.UNAVAILABLE,
                reason="No valid public policy sections are loaded in the retrieval index.",
                results=[],
                conflict_resolution=None,
                reference_date=ref_date.isoformat(),
            )

        query_terms = tokenize(cleaned_query)
        if not query_terms:
            return RetrievalResponse(
                query=cleaned_query,
                found=False,
                status=RetrievalStatus.NO_RELEVANT_SOURCE,
                reason="Query did not contain searchable policy keywords.",
                results=[],
                conflict_resolution=None,
                reference_date=ref_date.isoformat(),
            )

        query_bigrams = extract_bigrams(query_terms)

        scored: list[tuple[float, PolicySection, list[str], float]] = []
        for entry in self._index:
            score, matched_terms, max_idf = self._score_section(
                entry, query_terms, query_bigrams
            )
            if score > 0.0:
                scored.append((score, entry.section, matched_terms, max_idf))

        if not scored:
            return RetrievalResponse(
                query=cleaned_query,
                found=False,
                status=RetrievalStatus.NO_RELEVANT_SOURCE,
                reason="No public policy sections matched the query terms.",
                results=[],
                conflict_resolution=None,
                reference_date=ref_date.isoformat(),
            )

        # Deterministic ranking: score descending, then document_id, then section_number.
        scored.sort(
            key=lambda item: (-item[0], item[1].document_id, item[1].section_number)
        )

        # Reject weak accidental matches (e.g. a single generic word like "student").
        best_score, _best_sec, best_terms, best_idf = scored[0]
        unique_query_count = len(set(query_terms))
        weak_single_generic_hit = (
            unique_query_count >= 2
            and len(best_terms) == 1
            and best_idf < 2.2
            and best_score < 0.45
        )
        if best_score < self.MIN_RELEVANCE_SCORE or weak_single_generic_hit:
            return RetrievalResponse(
                query=cleaned_query,
                found=False,
                status=RetrievalStatus.WEAK_MATCH,
                reason=(
                    "Only weak or incidental keyword overlap was found; no public "
                    "policy provides sufficient evidence to answer this query."
                ),
                results=[],
                conflict_resolution=None,
                reference_date=ref_date.isoformat(),
            )

        # Filter to sufficiently relevant candidates before conflict resolution.
        score_floor = max(
            self.MIN_RELEVANCE_SCORE, best_score * self.RELATIVE_CUTOFF_RATIO
        )
        relevant_candidates = [item for item in scored if item[0] >= score_floor]

        # Resolve policy families for all candidate documents.
        family_resolutions: dict[str, FamilyResolution] = {}
        for _score, sec, _terms, _idf in relevant_candidates:
            fam_key = self._doc_to_family.get(sec.document_id)
            if fam_key and fam_key not in family_resolutions:
                family_resolutions[fam_key] = resolve_policy_family(
                    self._families[fam_key],
                    query=cleaned_query,
                    reference_date=ref_date,
                )

        # Determine the primary family (the family of the top-scoring passage).
        top_doc_id = relevant_candidates[0][1].document_id
        top_family_key = self._doc_to_family.get(top_doc_id)
        primary_resolution: FamilyResolution | None = (
            family_resolutions.get(top_family_key) if top_family_key else None
        )

        # If the primary policy family is ambiguous (e.g., missing dates,
        # future-dated only, or conflicting active versions), do not guess.
        if primary_resolution and primary_resolution.is_ambiguous:
            return RetrievalResponse(
                query=cleaned_query,
                found=False,
                status=RetrievalStatus.AMBIGUOUS_POLICY,
                reason=primary_resolution.info.reason,
                results=[],
                conflict_resolution=primary_resolution.info,
                reference_date=ref_date.isoformat(),
            )

        # Filter out sections from excluded (superseded/future/ambiguous) versions.
        filtered: list[tuple[float, PolicySection, list[str], float]] = []
        for item in relevant_candidates:
            sec = item[1]
            fam_key = self._doc_to_family.get(sec.document_id)
            resolution = family_resolutions.get(fam_key) if fam_key else None
            if resolution is not None:
                if resolution.is_ambiguous:
                    continue
                if sec.document_id not in resolution.allowed_document_ids:
                    continue
            filtered.append(item)

        if not filtered:
            conflict_info = (
                primary_resolution.info
                if primary_resolution
                else ConflictResolutionInfo(
                    status="ambiguous",
                    reason="No currently valid governing policy section remained after conflict resolution.",
                )
            )
            return RetrievalResponse(
                query=cleaned_query,
                found=False,
                status=RetrievalStatus.AMBIGUOUS_POLICY,
                reason=conflict_info.reason,
                results=[],
                conflict_resolution=conflict_info,
                reference_date=ref_date.isoformat(),
            )

        # Re-apply deterministic ordering and limit to top_k (without padding).
        filtered.sort(
            key=lambda item: (-item[0], item[1].document_id, item[1].section_number)
        )
        selected = filtered[:top_k]

        passages = [
            RetrievedPassage(
                document_id=sec.document_id,
                document=sec.document_title,
                section=sec.section_number,
                heading=sec.section_heading,
                text=sec.text,
                approval_date=(
                    sec.approval_date.isoformat() if sec.approval_date else None
                ),
                effective_date=(
                    sec.effective_date.isoformat() if sec.effective_date else None
                ),
                status=sec.status,
                category=sec.category,
                relevance_score=score,
                matched_terms=matched_terms,
            )
            for score, sec, matched_terms, _idf in selected
        ]

        selected_conflict_info: ConflictResolutionInfo | None = None
        if primary_resolution is not None:
            selected_conflict_info = primary_resolution.info

        return RetrievalResponse(
            query=cleaned_query,
            found=True,
            status=RetrievalStatus.FOUND,
            reason=f"Retrieved {len(passages)} relevant public policy section(s).",
            results=passages,
            conflict_resolution=selected_conflict_info,
            reference_date=ref_date.isoformat(),
        )
