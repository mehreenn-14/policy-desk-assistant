"""Modular document loader and Markdown section parser for public policies.

Enforces strict public-directory isolation: only Markdown files directly inside
the configured public policy directory are read. Restricted directories and
files outside the configured public directory are never accessed or indexed.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
import re

from app.services.retrieval.models import (
    DocumentValidationIssue,
    KnowledgeBaseLoadResult,
    PolicyDocument,
    PolicySection,
)

REQUIRED_METADATA_FIELDS = (
    "Document ID",
    "Document Title",
    "Category",
    "Approval Date",
    "Effective Date",
    "Status",
)

ALLOWED_STATUSES = {"active", "superseded"}

_METADATA_LINE_RE = re.compile(r"^- \*\*(.+?):\*\*\s*(.+?)\s*$")
_H1_RE = re.compile(r"^#\s+(.+?)\s*$")
_NUMBERED_HEADING_RE = re.compile(r"^(#{2,4})\s+(\d+(?:\.\d+)*)\s+(.+?)\s*$")
_ANY_SUBHEADING_RE = re.compile(r"^(#{2,4})\s+(.+?)\s*$")
_POLICY_ID_RE = re.compile(r"\bPOL-[A-Z]{3}-\d{3}\b")


class PublicKnowledgeBaseError(RuntimeError):
    """Raised when the configured public knowledge-base directory is unavailable."""


def _validate_public_directory(public_dir: Path) -> Path:
    """Verify the public directory exists, is readable, and is not restricted."""
    try:
        resolved = public_dir.resolve()
    except OSError as exc:
        raise PublicKnowledgeBaseError(
            f"Unable to resolve public knowledge-base path '{public_dir}': {exc}"
        ) from exc

    if not resolved.exists():
        raise PublicKnowledgeBaseError(
            f"Public knowledge-base directory does not exist: '{resolved}'"
        )

    if not resolved.is_dir():
        raise PublicKnowledgeBaseError(
            f"Public knowledge-base path is not a directory: '{resolved}'"
        )

    if any(part.lower() == "restricted" for part in resolved.parts):
        raise PublicKnowledgeBaseError(
            "Refusing to load policies from a restricted directory."
        )

    return resolved


def _parse_iso_date(
    raw_value: str | None,
    field_name: str,
    file_name: str,
    issues: list[DocumentValidationIssue],
) -> date | None:
    """Parse a YYYY-MM-DD date string or record a validation issue."""
    if not raw_value:
        return None
    try:
        return date.fromisoformat(raw_value.strip())
    except ValueError:
        issues.append(
            DocumentValidationIssue(
                file_name=file_name,
                code="malformed_date",
                message=f"Malformed {field_name} '{raw_value}' (expected YYYY-MM-DD).",
            )
        )
        return None


def _extract_policy_ids(raw_value: str | None) -> list[str]:
    """Extract policy IDs (e.g., POL-REF-005) referenced in supersession fields."""
    if not raw_value:
        return []
    return list(dict.fromkeys(_POLICY_ID_RE.findall(raw_value)))


def parse_policy_markdown(content: str, file_name: str) -> PolicyDocument:
    """Parse a single Markdown policy document into metadata and numbered sections."""
    issues: list[DocumentValidationIssue] = []
    lines = content.splitlines()

    metadata: dict[str, str] = {}
    h1_title: str | None = None
    body_start_idx = 0
    found_divider = False

    # Parse top header metadata (everything before the first horizontal rule or
    # first level-2+ heading).
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if h1_title is None:
            h1_match = _H1_RE.match(stripped)
            if h1_match:
                h1_title = h1_match.group(1).strip()
                continue

        if stripped == "---":
            body_start_idx = idx + 1
            found_divider = True
            break

        if _ANY_SUBHEADING_RE.match(stripped):
            body_start_idx = idx
            break

        meta_match = _METADATA_LINE_RE.match(stripped)
        if meta_match:
            key = meta_match.group(1).strip()
            value = meta_match.group(2).strip().strip("`")
            metadata[key] = value

    if not found_divider and body_start_idx == 0:
        # No divider and no subheadings detected in header scan; scan full body.
        body_start_idx = 0

    for required_field in REQUIRED_METADATA_FIELDS:
        if not metadata.get(required_field):
            issues.append(
                DocumentValidationIssue(
                    file_name=file_name,
                    code="missing_metadata",
                    message=f"Missing required metadata field: '{required_field}'.",
                )
            )

    document_id = metadata.get("Document ID")
    title = metadata.get("Document Title") or h1_title
    category = metadata.get("Category")
    approval_date = _parse_iso_date(
        metadata.get("Approval Date"), "Approval Date", file_name, issues
    )
    effective_date = _parse_iso_date(
        metadata.get("Effective Date"), "Effective Date", file_name, issues
    )

    if approval_date and effective_date and effective_date < approval_date:
        issues.append(
            DocumentValidationIssue(
                file_name=file_name,
                code="invalid_date_order",
                message=(
                    f"Effective Date ({effective_date.isoformat()}) precedes "
                    f"Approval Date ({approval_date.isoformat()})."
                ),
            )
        )

    raw_status = metadata.get("Status")
    status: str | None = raw_status.strip().lower() if raw_status else None
    if status and status not in ALLOWED_STATUSES:
        issues.append(
            DocumentValidationIssue(
                file_name=file_name,
                code="invalid_status",
                message=(
                    f"Unrecognized policy status '{raw_status}'. "
                    f"Expected one of: {sorted(ALLOWED_STATUSES)}."
                ),
            )
        )

    supersedes = _extract_policy_ids(metadata.get("Supersedes"))
    superseded_by = _extract_policy_ids(metadata.get("Superseded By"))
    responsible_department = metadata.get("Responsible Department")
    applies_to = metadata.get("Applies To")

    # Parse numbered sections from body_start_idx onward.
    raw_sections: list[tuple[int, str, str, str | None, list[str]]] = []
    current_level: int | None = None
    current_number: str | None = None
    current_heading: str | None = None
    current_parent: str | None = None
    current_lines: list[str] = []
    last_h2_heading: str | None = None

    def flush_section() -> None:
        if current_number is not None and current_heading is not None and current_level is not None:
            raw_sections.append(
                (
                    current_level,
                    current_number,
                    current_heading,
                    current_parent,
                    list(current_lines),
                )
            )

    for line in lines[body_start_idx:]:
        stripped = line.strip()
        numbered_match = _NUMBERED_HEADING_RE.match(stripped)
        if numbered_match:
            flush_section()
            hashes, sec_num, sec_title = numbered_match.groups()
            level = len(hashes)
            if level == 2:
                last_h2_heading = sec_title.strip()
                parent = None
            else:
                parent = last_h2_heading

            current_level = level
            current_number = sec_num.strip()
            current_heading = sec_title.strip()
            current_parent = parent
            current_lines = []
            continue

        # Check for unnumbered subheadings (## or ### without a section number)
        any_heading_match = _ANY_SUBHEADING_RE.match(stripped)
        if any_heading_match:
            flush_section()
            current_level = None
            current_number = None
            current_heading = None
            current_parent = None
            current_lines = []
            issues.append(
                DocumentValidationIssue(
                    file_name=file_name,
                    code="missing_section_identifier",
                    message=(
                        f"Heading '{any_heading_match.group(2).strip()}' is missing "
                        "a numeric section identifier."
                    ),
                )
            )
            continue

        if current_number is not None:
            current_lines.append(line)

    flush_section()

    if not raw_sections:
        issues.append(
            DocumentValidationIssue(
                file_name=file_name,
                code="missing_sections",
                message="No numbered policy sections were found in the document.",
            )
        )

    sections: list[PolicySection] = []
    for _level, sec_num, sec_heading, parent_heading, body_lines in raw_sections:
        body_text = "\n".join(body_lines).strip()
        # Skip empty container headings (e.g., "## 2.0 Attendance Expectations"
        # followed immediately by "### 2.1 ...") so search results always
        # contain substantive policy passages.
        if not body_text:
            continue

        sections.append(
            PolicySection(
                document_id=document_id or "UNKNOWN",
                document_title=title or file_name,
                category=category or "Uncategorized",
                section_number=sec_num,
                section_heading=sec_heading,
                parent_heading=parent_heading,
                text=body_text,
                approval_date=approval_date,
                effective_date=effective_date,
                status=status or "unknown",
                supersedes=supersedes,
                superseded_by=superseded_by,
                applies_to=applies_to,
                source_file=file_name,
            )
        )

    if raw_sections and not sections:
        issues.append(
            DocumentValidationIssue(
                file_name=file_name,
                code="empty_sections",
                message="Numbered headings were found, but none contained body text.",
            )
        )

    is_valid = len(issues) == 0
    return PolicyDocument(
        document_id=document_id,
        title=title,
        category=category,
        approval_date=approval_date,
        effective_date=effective_date,
        status=status,
        responsible_department=responsible_department,
        applies_to=applies_to,
        supersedes=supersedes,
        superseded_by=superseded_by,
        source_file=file_name,
        sections=sections,
        issues=issues,
        is_valid=is_valid,
    )


def load_public_policies(public_dir: Path) -> KnowledgeBaseLoadResult:
    """Load and validate all Markdown policy documents from the public directory.

    Enforces strict boundary isolation:
    - Reads only ``*.md`` files located directly inside ``public_dir``.
    - Rejects any symlink or path that resolves outside ``public_dir``.
    - Never traverses parent or sibling directories such as ``restricted/``.
    - Detects duplicate Document IDs and records explicit validation issues.
    """
    resolved_dir = _validate_public_directory(public_dir)

    documents: list[PolicyDocument] = []
    indexed_sections: list[PolicySection] = []
    all_issues: list[DocumentValidationIssue] = []
    seen_doc_ids: dict[str, str] = {}

    try:
        md_paths = sorted(resolved_dir.glob("*.md"), key=lambda p: p.name.lower())
    except OSError as exc:
        raise PublicKnowledgeBaseError(
            f"Failed to list files in public knowledge-base directory '{resolved_dir}': {exc}"
        ) from exc

    for path in md_paths:
        # Enforce strict containment inside resolved_dir (blocks symlink escapes).
        try:
            resolved_file = path.resolve()
            resolved_file.relative_to(resolved_dir)
        except (OSError, ValueError):
            all_issues.append(
                DocumentValidationIssue(
                    file_name=path.name,
                    code="outside_public_boundary",
                    message=(
                        f"Skipped '{path.name}' because it resolves outside the "
                        "configured public knowledge-base directory."
                    ),
                )
            )
            continue

        if not resolved_file.is_file():
            continue

        try:
            content = resolved_file.read_text(encoding="utf-8")
        except OSError as exc:
            all_issues.append(
                DocumentValidationIssue(
                    file_name=path.name,
                    code="read_error",
                    message=f"Could not read '{path.name}': {exc}",
                )
            )
            continue

        doc = parse_policy_markdown(content, file_name=path.name)

        # Defense-in-depth Layer 4 check: never index internal/confidential records
        # even if a restricted file were accidentally placed inside public_dir.
        if (
            (doc.document_id and doc.document_id.strip().upper().startswith("INT-"))
            or "CONFIDENTIAL — INTERNAL USE ONLY" in content.upper()
            or "staff_contact_sheet" in path.name.lower()
        ):
            all_issues.append(
                DocumentValidationIssue(
                    file_name=path.name,
                    code="restricted_document_blocked",
                    message=(
                        f"Blocked '{path.name}' from public indexing because it "
                        "contains restricted/confidential classification markers."
                    ),
                )
            )
            continue

        # Check for duplicate Document IDs across loaded files.
        if doc.document_id:
            if doc.document_id in seen_doc_ids:
                dup_issue = DocumentValidationIssue(
                    file_name=path.name,
                    code="duplicate_document_id",
                    message=(
                        f"Duplicate Document ID '{doc.document_id}' also found in "
                        f"'{seen_doc_ids[doc.document_id]}'."
                    ),
                )
                doc.issues.append(dup_issue)
                doc.is_valid = False
            else:
                seen_doc_ids[doc.document_id] = path.name

        documents.append(doc)
        all_issues.extend(doc.issues)

        if doc.is_valid:
            indexed_sections.extend(doc.sections)

    return KnowledgeBaseLoadResult(
        public_dir=str(resolved_dir),
        documents=documents,
        sections=indexed_sections,
        issues=all_issues,
    )
