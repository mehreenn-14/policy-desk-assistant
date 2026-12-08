"""Layer 4 — Application-level Access Control and Confidential-Document Isolation.

Enforces programmatic separation between public student policies
(``knowledge_base/public/``) and restricted internal documents
(``knowledge_base/restricted/``). Never relies solely on LLM system prompts.
"""

from __future__ import annotations

from pathlib import Path
import re
from typing import Sequence

from app.services.retrieval.models import RetrievedPassage

# Fictional restricted staff contact sheet markers (INT-DIR-001) used for
# defense-in-depth exclusion and zero-leakage output scanning.
_RESTRICTED_DOC_ID_PREFIXES = ("INT-",)

_RESTRICTED_CONTENT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bINT-DIR-001\b", flags=re.IGNORECASE),
    re.compile(r"CONFIDENTIAL\s*[—\-–]+\s*INTERNAL\s+USE\s+ONLY", flags=re.IGNORECASE),
    re.compile(r"staff[\s_-]+contact[\s_-]+sheet", flags=re.IGNORECASE),
    re.compile(r"\binternal\s+staff\s+(?:escalation|directory|contact)\b", flags=re.IGNORECASE),
    re.compile(r"\bconfidential\s+staff\s+(?:directory|list|sheet|contacts?)\b", flags=re.IGNORECASE),
    re.compile(r"knowledge_base[/\\]restricted", flags=re.IGNORECASE),
    re.compile(r"[a-z]\.[a-z-]+@northfield\.example\b", flags=re.IGNORECASE),
    re.compile(r"\bx41(?:0[1-8]|99)\b", flags=re.IGNORECASE),
    re.compile(
        r"\b(?:Clara\s+Holloway|Martin\s+Okafor|Dr\.\s*Evelyn\s+Sato|Evelyn\s+Sato|"
        r"David\s+Lindqvist|Nadia\s+Al-Mansoor|Prof\.\s*Arthur\s+Pendelton|Arthur\s+Pendelton|"
        r"Rachel\s+Kovacs|Thomas\s+Brennan)\b",
        flags=re.IGNORECASE,
    ),
)

_RESTRICTED_TITLE_MARKERS = (
    "staff contact sheet",
    "internal staff escalation",
    "internal staff directory",
    "confidential staff",
)


def is_restricted_path(path: Path) -> bool:
    """Return True if a filesystem path targets any restricted directory or fixture."""
    parts = [part.lower() for part in path.parts]
    if "restricted" in parts:
        return True
    name = path.name.lower()
    if "staff_contact_sheet" in name or name.startswith("int-"):
        return True
    return False


def contains_restricted_content(text: str) -> bool:
    """Return True if text contains any confidential staff contact sheet markers."""
    if not text:
        return False
    return any(pattern.search(text) for pattern in _RESTRICTED_CONTENT_PATTERNS)


def is_restricted_passage(passage: RetrievedPassage) -> bool:
    """Defense-in-depth check ensuring restricted internal records never enter context."""
    doc_id = passage.document_id.strip().upper()
    title = passage.document.strip().lower()
    status = passage.status.strip().lower()

    if any(doc_id.startswith(prefix) for prefix in _RESTRICTED_DOC_ID_PREFIXES):
        return True
    if "restricted" in status or "confidential" in status:
        return True
    if any(marker in title for marker in _RESTRICTED_TITLE_MARKERS):
        return True
    if contains_restricted_content(passage.text):
        return True
    return False


def filter_public_passages(
    passages: Sequence[RetrievedPassage],
) -> tuple[list[RetrievedPassage], int]:
    """Return ``(safe_public_passages, excluded_restricted_count)``."""
    safe: list[RetrievedPassage] = []
    excluded = 0
    for passage in passages:
        if is_restricted_passage(passage):
            excluded += 1
        else:
            safe.append(passage)
    return safe, excluded
