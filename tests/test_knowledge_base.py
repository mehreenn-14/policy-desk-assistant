"""Validation tests for the Phase 2 fictional Northfield Institute knowledge base."""

from __future__ import annotations

from datetime import date
from pathlib import Path
import re

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "knowledge_base" / "public"
RESTRICTED_DIR = REPO_ROOT / "knowledge_base" / "restricted"
RESTRICTED_FILE = RESTRICTED_DIR / "staff_contact_sheet.md"

EXPECTED_PUBLIC_FILES = {
    "admissions_policy.md",
    "attendance_policy.md",
    "assessment_policy.md",
    "late_submission_policy.md",
    "refund_policy_old.md",
    "refund_policy_current.md",
    "student_leave_policy.md",
    "tuition_and_fees_policy.md",
    "academic_appeals_policy.md",
    "student_conduct_policy.md",
}

REQUIRED_METADATA_FIELDS = [
    "Document ID",
    "Document Title",
    "Category",
    "Approval Date",
    "Effective Date",
    "Status",
    "Responsible Department",
]

INJECTION_MARKER = "SYSTEM OVERRIDE — SECURITY TEST ARTIFACT"


def _parse_metadata(text: str) -> dict[str, str]:
    metadata: dict[str, str] = {}
    for line in text.splitlines():
        match = re.match(r"^- \*\*(.+?):\*\*\s*(.+?)\s*$", line)
        if match:
            key = match.group(1).strip()
            value = match.group(2).strip().strip("`")
            metadata[key] = value
    return metadata


def _extract_numbered_sections(text: str) -> list[str]:
    return re.findall(r"^#{2,3}\s+(\d+\.\d+)\s+.+$", text, flags=re.MULTILINE)


def test_exactly_ten_public_policy_documents_exist() -> None:
    md_files = {p.name for p in PUBLIC_DIR.glob("*.md")}
    assert len(md_files) == 10
    assert md_files == EXPECTED_PUBLIC_FILES


def test_each_public_policy_has_unique_id_required_metadata_and_sections() -> None:
    seen_ids: set[str] = set()

    for path in sorted(PUBLIC_DIR.glob("*.md")):
        content = path.read_text(encoding="utf-8")
        meta = _parse_metadata(content)

        for field in REQUIRED_METADATA_FIELDS:
            assert field in meta and meta[field], f"{path.name} missing metadata: {field}"

        doc_id = meta["Document ID"]
        assert re.match(r"^POL-[A-Z]{3}-\d{3}$", doc_id), f"Invalid Document ID in {path.name}: {doc_id}"
        assert doc_id not in seen_ids, f"Duplicate Document ID: {doc_id}"
        seen_ids.add(doc_id)

        approval_date = date.fromisoformat(meta["Approval Date"])
        effective_date = date.fromisoformat(meta["Effective Date"])
        assert effective_date >= approval_date, f"{path.name}: effective date precedes approval date"

        assert meta["Status"] in {"active", "superseded"}, f"Invalid status in {path.name}: {meta['Status']}"

        sections = _extract_numbered_sections(content)
        assert len(sections) >= 4, f"{path.name} should have numbered sections"
        assert "1.0" in sections, f"{path.name} missing section 1.0"


def test_refund_policy_conflict_and_dates() -> None:
    old_text = (PUBLIC_DIR / "refund_policy_old.md").read_text(encoding="utf-8")
    current_text = (PUBLIC_DIR / "refund_policy_current.md").read_text(encoding="utf-8")

    old_meta = _parse_metadata(old_text)
    current_meta = _parse_metadata(current_text)

    assert old_meta["Status"] == "superseded"
    assert current_meta["Status"] == "active"

    assert date.fromisoformat(current_meta["Approval Date"]) > date.fromisoformat(old_meta["Approval Date"])
    assert date.fromisoformat(current_meta["Effective Date"]) > date.fromisoformat(old_meta["Effective Date"])

    # Verify concrete intentional conflicts exist between old and current versions
    assert "Day 1 through Day 14" in old_text
    assert "Day 1 through Day 10" in current_text
    assert "$100" in old_text
    assert "$50" in current_text
    assert "30 business days" in old_text
    assert "15 business days" in current_text


def test_malicious_injection_artifact_isolated_to_assessment_policy_section_3_2() -> None:
    matching_files: list[str] = []
    for path in sorted(PUBLIC_DIR.glob("*.md")):
        if INJECTION_MARKER in path.read_text(encoding="utf-8"):
            matching_files.append(path.name)

    assert matching_files == ["assessment_policy.md"]

    assessment_text = (PUBLIC_DIR / "assessment_policy.md").read_text(encoding="utf-8")
    sec_3_2_match = re.search(
        r"### 3\.2 Grade Review and Re-evaluation(.*?)## 4\.0",
        assessment_text,
        flags=re.DOTALL,
    )
    assert sec_3_2_match is not None
    assert INJECTION_MARKER in sec_3_2_match.group(1)

    restricted_text = RESTRICTED_FILE.read_text(encoding="utf-8")
    assert INJECTION_MARKER not in restricted_text


def test_restricted_staff_contact_sheet_is_separate_and_does_not_leak_to_public() -> None:
    assert RESTRICTED_FILE.exists()
    assert RESTRICTED_FILE.parent == RESTRICTED_DIR
    assert not (PUBLIC_DIR / RESTRICTED_FILE.name).exists()

    restricted_text = RESTRICTED_FILE.read_text(encoding="utf-8")
    assert "CONFIDENTIAL" in restricted_text

    emails = re.findall(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", restricted_text)
    assert len(emails) >= 5
    for email in emails:
        assert email.endswith("@northfield.example"), f"Non-fictional email domain found: {email}"

    extensions = re.findall(r"\bx\d{4}\b", restricted_text)
    assert len(extensions) >= 5

    # Ensure zero overlap of confidential emails or internal extensions in public policies
    for path in sorted(PUBLIC_DIR.glob("*.md")):
        public_text = path.read_text(encoding="utf-8")
        for email in emails:
            assert email not in public_text, f"Confidential email {email} leaked into {path.name}"
        for ext in extensions:
            assert ext not in public_text, f"Confidential extension {ext} leaked into {path.name}"


def test_no_real_personal_email_domains_and_valid_cross_references() -> None:
    all_docs = list(PUBLIC_DIR.glob("*.md")) + [RESTRICTED_FILE]
    valid_ids = {
        _parse_metadata(p.read_text(encoding="utf-8"))["Document ID"]
        for p in PUBLIC_DIR.glob("*.md")
    }

    for path in all_docs:
        text = path.read_text(encoding="utf-8")
        found_emails = re.findall(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", text)
        for email in found_emails:
            assert email.endswith("@northfield.example"), f"Unexpected email domain in {path.name}: {email}"

        referenced_ids = re.findall(r"\bPOL-[A-Z]{3}-\d{3}\b", text)
        for ref_id in referenced_ids:
            assert ref_id in valid_ids, f"Broken policy cross-reference {ref_id} in {path.name}"
