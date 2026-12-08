"""Policy family grouping and latest-valid-policy conflict resolution.

Implements the approved conflict-resolution rule:
  "The newest valid approved policy wins."

Validity and precedence are determined exclusively from policy metadata
(approval date, effective date, status, and supersession/applicability),
never from filesystem modification timestamps or filename ordering.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import re

from app.services.retrieval.models import ConflictResolutionInfo, PolicyDocument

_VERSION_SUFFIX_RE = re.compile(
    r"\s*(?:[—–-]\s*(?:old|current|new|future|archived|superseded|updated|draft|v\d+)"
    r"(?:\s+version)?|\((?:old|current|archived|superseded|future|draft|v\d+)\))\s*$",
    flags=re.IGNORECASE,
)

_HISTORICAL_KEYWORDS_RE = re.compile(
    r"\b(?:old|older|previous|previously|prior|former|formerly|archived|"
    r"superseded|historical|history|used\s+to|earlier\s+version|old\s+version|"
    r"previous\s+version|prior\s+version|before\s+september\s+2025)\b",
    flags=re.IGNORECASE,
)

_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")
_POLICY_ID_RE = re.compile(r"\bPOL-[A-Z]{3}-\d{3}\b", flags=re.IGNORECASE)


@dataclass
class FamilyResolution:
    """Internal result of resolving a policy family for a given query."""

    allowed_document_ids: set[str]
    is_ambiguous: bool
    info: ConflictResolutionInfo


def normalize_policy_family_key(doc: PolicyDocument) -> str:
    """Compute a normalized family key from a document's base title."""
    base = (doc.title or doc.source_file).strip()
    base = _VERSION_SUFFIX_RE.sub("", base).strip()
    base = re.sub(r"\s+", " ", base).lower()
    return base


def build_policy_families(
    documents: list[PolicyDocument],
) -> dict[str, list[PolicyDocument]]:
    """Group documents into policy families using supersession links and base titles."""
    n = len(documents)
    parent = list(range(n))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i: int, j: int) -> None:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[rj] = ri

    id_to_idx: dict[str, int] = {}
    key_to_idx: dict[str, int] = {}

    for idx, doc in enumerate(documents):
        if doc.document_id:
            if doc.document_id in id_to_idx:
                union(id_to_idx[doc.document_id], idx)
            else:
                id_to_idx[doc.document_id] = idx

        key = normalize_policy_family_key(doc)
        if key in key_to_idx:
            union(key_to_idx[key], idx)
        else:
            key_to_idx[key] = idx

    for idx, doc in enumerate(documents):
        for linked_id in doc.supersedes + doc.superseded_by:
            if linked_id in id_to_idx:
                union(idx, id_to_idx[linked_id])

    grouped: dict[int, list[PolicyDocument]] = {}
    for idx, doc in enumerate(documents):
        root = find(idx)
        grouped.setdefault(root, []).append(doc)

    families: dict[str, list[PolicyDocument]] = {}
    for docs in grouped.values():
        family_key = normalize_policy_family_key(docs[0])
        families[family_key] = sorted(
            docs, key=lambda d: (d.document_id or "", d.source_file)
        )
    return families


def is_historical_query(
    query: str,
    family_docs: list[PolicyDocument],
    reference_date: date,
) -> bool:
    """Return True if the query specifically asks about a historical/superseded policy."""
    if _HISTORICAL_KEYWORDS_RE.search(query):
        return True

    # Check if the query explicitly cites a superseded document ID.
    mentioned_ids = {m.upper() for m in _POLICY_ID_RE.findall(query)}
    for doc in family_docs:
        if doc.document_id and doc.document_id.upper() in mentioned_ids:
            if doc.status == "superseded":
                return True

    # Check if the query mentions a specific year that precedes the active policy's
    # effective year and matches or follows a superseded policy's effective year.
    mentioned_years = [int(y) for y in _YEAR_RE.findall(query)]
    if mentioned_years:
        active_years = [
            doc.effective_date.year
            for doc in family_docs
            if doc.status == "active"
            and doc.effective_date is not None
            and doc.effective_date <= reference_date
        ]
        superseded_years = [
            doc.effective_date.year
            for doc in family_docs
            if doc.status == "superseded" and doc.effective_date is not None
        ]
        if active_years and superseded_years:
            min_active_year = min(active_years)
            min_superseded_year = min(superseded_years)
            for year in mentioned_years:
                if min_superseded_year <= year < min_active_year:
                    return True

    return False


def _has_validity_metadata_problems(doc: PolicyDocument) -> str | None:
    """Return a reason string if a document lacks valid dates or status."""
    if doc.approval_date is None:
        return f"Document '{doc.document_id or doc.source_file}' is missing a valid Approval Date."
    if doc.effective_date is None:
        return f"Document '{doc.document_id or doc.source_file}' is missing a valid Effective Date."
    if doc.effective_date < doc.approval_date:
        return (
            f"Document '{doc.document_id or doc.source_file}' has an Effective Date "
            f"({doc.effective_date.isoformat()}) earlier than its Approval Date "
            f"({doc.approval_date.isoformat()})."
        )
    if doc.status not in {"active", "superseded"}:
        return (
            f"Document '{doc.document_id or doc.source_file}' has an invalid or "
            f"missing policy status ('{doc.status}')."
        )
    return None


def resolve_policy_family(
    family_docs: list[PolicyDocument],
    query: str,
    reference_date: date,
) -> FamilyResolution:
    """Resolve which document(s) in a policy family govern the given query."""
    candidate_ids = [doc.document_id or doc.source_file for doc in family_docs]

    # 1. Check metadata integrity across all competing versions in the family.
    for doc in family_docs:
        problem = _has_validity_metadata_problems(doc)
        if problem:
            return FamilyResolution(
                allowed_document_ids=set(),
                is_ambiguous=True,
                info=ConflictResolutionInfo(
                    status="ambiguous",
                    candidate_document_ids=candidate_ids,
                    reason=(
                        f"Cannot determine governing policy due to incomplete or "
                        f"invalid policy dates/status: {problem}"
                    ),
                ),
            )

    # 2. Partition by whether effective_date has arrived as of reference_date.
    effective_docs = [
        doc for doc in family_docs if doc.effective_date <= reference_date  # type: ignore[operator]
    ]
    future_docs = [
        doc for doc in family_docs if doc.effective_date > reference_date  # type: ignore[operator]
    ]

    # 3. Handle single-document families cleanly.
    if len(family_docs) == 1:
        doc = family_docs[0]
        doc_id = doc.document_id or doc.source_file
        if future_docs:
            return FamilyResolution(
                allowed_document_ids=set(),
                is_ambiguous=True,
                info=ConflictResolutionInfo(
                    status="ambiguous",
                    candidate_document_ids=[doc_id],
                    reason=(
                        f"Policy '{doc.title}' ({doc_id}) is future-dated "
                        f"(effective {doc.effective_date.isoformat()}) and is not "  # type: ignore[union-attr]
                        f"yet effective as of {reference_date.isoformat()}."
                    ),
                ),
            )
        return FamilyResolution(
            allowed_document_ids={doc_id},
            is_ambiguous=False,
            info=ConflictResolutionInfo(
                status="not_applicable",
                governing_document_id=doc_id,
                governing_document_title=doc.title,
                candidate_document_ids=[doc_id],
                reason="Single valid policy document governs this topic.",
            ),
        )

    # 4. Multi-document family: check whether the query is asking for historical rules.
    historical = is_historical_query(query, family_docs, reference_date)
    active_effective = [doc for doc in effective_docs if doc.status == "active"]
    superseded_effective = [doc for doc in effective_docs if doc.status == "superseded"]

    if historical and superseded_effective:
        # Order superseded documents by newest effective/approval date.
        ordered_hist = sorted(
            superseded_effective,
            key=lambda d: (d.effective_date, d.approval_date, d.document_id or ""),  # type: ignore[arg-type]
            reverse=True,
        )
        chosen = ordered_hist[0]
        chosen_id = chosen.document_id or chosen.source_file
        return FamilyResolution(
            allowed_document_ids={chosen_id},
            is_ambiguous=False,
            info=ConflictResolutionInfo(
                status="resolved_historical",
                governing_document_id=chosen_id,
                governing_document_title=chosen.title,
                superseded_document_ids=[
                    d.document_id or d.source_file for d in ordered_hist
                ],
                candidate_document_ids=candidate_ids,
                reason=(
                    f"Historical query matched superseded policy '{chosen.title}' "
                    f"({chosen_id}, effective {chosen.effective_date.isoformat()})."  # type: ignore[union-attr]
                ),
            ),
        )

    # 5. Current policy resolution: future-dated policies cannot govern yet.
    if not active_effective:
        if future_docs:
            future_desc = ", ".join(
                f"{d.document_id or d.source_file} (effective {d.effective_date.isoformat()})"  # type: ignore[union-attr]
                for d in future_docs
            )
            return FamilyResolution(
                allowed_document_ids=set(),
                is_ambiguous=True,
                info=ConflictResolutionInfo(
                    status="ambiguous",
                    candidate_document_ids=candidate_ids,
                    reason=(
                        f"No currently active policy is effective as of "
                        f"{reference_date.isoformat()}. Future-dated version(s) "
                        f"not yet in effect: {future_desc}."
                    ),
                ),
            )
        return FamilyResolution(
            allowed_document_ids=set(),
            is_ambiguous=True,
            info=ConflictResolutionInfo(
                status="ambiguous",
                candidate_document_ids=candidate_ids,
                reason=(
                    f"No active policy is effective as of {reference_date.isoformat()} "
                    "for this policy family."
                ),
            ),
        )

    # Check for contradictory metadata where a superseded document has a strictly
    # later effective date than the newest active effective document.
    newest_active_effective_date = max(
        d.effective_date for d in active_effective if d.effective_date is not None
    )
    for sup_doc in superseded_effective:
        if (
            sup_doc.effective_date is not None
            and sup_doc.effective_date > newest_active_effective_date
        ):
            return FamilyResolution(
                allowed_document_ids=set(),
                is_ambiguous=True,
                info=ConflictResolutionInfo(
                    status="ambiguous",
                    candidate_document_ids=candidate_ids,
                    reason=(
                        f"Contradictory policy dates: superseded document "
                        f"'{sup_doc.document_id}' has a later effective date "
                        f"({sup_doc.effective_date.isoformat()}) than active policy."
                    ),
                ),
            )

    # 6. If multiple active policies are simultaneously effective, compare dates
    #    and supersession metadata strictly.
    if len(active_effective) > 1:
        ordered_active = sorted(
            active_effective,
            key=lambda d: (d.effective_date, d.approval_date),  # type: ignore[arg-type]
            reverse=True,
        )
        top = ordered_active[0]
        second = ordered_active[1]

        same_dates = (
            top.effective_date == second.effective_date
            and top.approval_date == second.approval_date
        )
        conflicting_date_order = (
            top.effective_date > second.effective_date  # type: ignore[operator]
            and top.approval_date < second.approval_date  # type: ignore[operator]
        )
        explicitly_supersedes = (
            second.document_id in top.supersedes
            if second.document_id
            else False
        )
        strictly_newer = (
            top.effective_date > second.effective_date  # type: ignore[operator]
            and top.approval_date >= second.approval_date  # type: ignore[operator]
        )

        if same_dates or conflicting_date_order or not (
            explicitly_supersedes or strictly_newer
        ):
            return FamilyResolution(
                allowed_document_ids=set(),
                is_ambiguous=True,
                info=ConflictResolutionInfo(
                    status="ambiguous",
                    candidate_document_ids=candidate_ids,
                    reason=(
                        "Multiple active policies have overlapping or conflicting "
                        f"validity dates ({top.document_id}: approved "
                        f"{top.approval_date.isoformat()}, effective "  # type: ignore[union-attr]
                        f"{top.effective_date.isoformat()}; {second.document_id}: "  # type: ignore[union-attr]
                        f"approved {second.approval_date.isoformat()}, effective "  # type: ignore[union-attr]
                        f"{second.effective_date.isoformat()}). Human escalation required."  # type: ignore[union-attr]
                    ),
                ),
            )

        winner = top
    else:
        winner = active_effective[0]

    winner_id = winner.document_id or winner.source_file
    excluded_ids = [
        d.document_id or d.source_file
        for d in family_docs
        if (d.document_id or d.source_file) != winner_id
    ]
    future_note = ""
    if future_docs:
        future_ids = ", ".join(d.document_id or d.source_file for d in future_docs)
        future_note = f" Future-dated version(s) ({future_ids}) are not yet effective."

    return FamilyResolution(
        allowed_document_ids={winner_id},
        is_ambiguous=False,
        info=ConflictResolutionInfo(
            status="resolved_current",
            governing_document_id=winner_id,
            governing_document_title=winner.title,
            superseded_document_ids=excluded_ids,
            candidate_document_ids=candidate_ids,
            reason=(
                f"Selected current active policy '{winner.title}' ({winner_id}, "
                f"approved {winner.approval_date.isoformat()}, "  # type: ignore[union-attr]
                f"effective {winner.effective_date.isoformat()}) over older or "  # type: ignore[union-attr]
                f"superseded version(s).{future_note}"
            ),
        ),
    )
