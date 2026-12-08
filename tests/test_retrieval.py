"""Unit and integration tests for the Phase 3 Policy Retrieval and Citation Engine."""

from __future__ import annotations

from datetime import date
import os
from pathlib import Path
import shutil

from fastapi.testclient import TestClient
import pytest

from app.backend.main import app
from app.core.config import get_settings
from app.services.retrieval import (
    PolicyRetrievalEngine,
    PublicKnowledgeBaseError,
    RetrievalStatus,
    load_public_policies,
    parse_policy_markdown,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DIR = REPO_ROOT / "knowledge_base" / "public"
RESTRICTED_DIR = REPO_ROOT / "knowledge_base" / "restricted"


# ---------------------------------------------------------------------------
# 1. Document Loading and Parsing
# ---------------------------------------------------------------------------


def test_public_policy_documents_load_successfully() -> None:
    """All 10 provisional Phase 2 public policy documents should load without errors."""
    result = load_public_policies(PUBLIC_DIR)

    assert len(result.documents) == 10
    assert len(result.valid_documents) == 10
    assert result.issues == []
    assert len(result.sections) > 40


def test_metadata_is_extracted_correctly() -> None:
    """Document ID, title, category, dates, status, and supersession metadata survive parsing."""
    result = load_public_policies(PUBLIC_DIR)
    by_id = {doc.document_id: doc for doc in result.documents}

    attendance = by_id["POL-ATT-002"]
    assert attendance.title == "Attendance Policy"
    assert attendance.category == "Academic Regulations"
    assert attendance.approval_date == date(2025, 6, 15)
    assert attendance.effective_date == date(2025, 9, 1)
    assert attendance.status == "active"

    refund_current = by_id["POL-REF-006"]
    assert refund_current.title == "Refund Policy — Current Version"
    assert refund_current.approval_date == date(2025, 7, 15)
    assert refund_current.effective_date == date(2025, 9, 1)
    assert refund_current.status == "active"
    assert "POL-REF-005" in refund_current.supersedes

    refund_old = by_id["POL-REF-005"]
    assert refund_old.status == "superseded"
    assert "POL-REF-006" in refund_old.superseded_by


def test_numbered_sections_are_extracted_correctly() -> None:
    """Numbered sections are extracted separately without combining unrelated sections."""
    result = load_public_policies(PUBLIC_DIR)
    by_id = {doc.document_id: doc for doc in result.documents}
    attendance_sections = {s.section_number: s for s in by_id["POL-ATT-002"].sections}

    assert "1.0" in attendance_sections
    assert "2.1" in attendance_sections
    assert "2.2" in attendance_sections
    assert "4.2" in attendance_sections
    assert "5.0" in attendance_sections

    assert attendance_sections["2.1"].section_heading == "Minimum Attendance Requirement"
    assert attendance_sections["2.1"].parent_heading == "Attendance Expectations"
    assert "80%" in attendance_sections["2.1"].text
    # Ensure Section 2.2 content did not bleed into Section 2.1
    assert "Bereavement" not in attendance_sections["2.1"].text
    assert "Bereavement" in attendance_sections["2.2"].text


def test_multi_paragraph_sections_are_preserved() -> None:
    """Multi-paragraph section bodies must remain intact under their section heading."""
    result = load_public_policies(PUBLIC_DIR)
    by_id = {doc.document_id: doc for doc in result.documents}
    refund_sections = {s.section_number: s for s in by_id["POL-REF-006"].sections}

    sec_2_1 = refund_sections["2.1"]
    assert "Day 1 through Day 10" in sec_2_1.text
    assert "Summer Term" in sec_2_1.text
    assert "\n\n" in sec_2_1.text


def test_missing_metadata_malformed_dates_and_missing_section_ids_detected() -> None:
    """Malformed documents must be flagged explicitly instead of treated as valid."""
    malformed_md = """# Broken Policy

- **Document ID:** `POL-BRK-001`
- **Category:** Testing
- **Approval Date:** `2025-13-45`
- **Status:** `active`

---

## Unnumbered Heading
This section has no numeric identifier.

## 1.0 Valid Numbered Section
Some body text here.
"""
    doc = parse_policy_markdown(malformed_md, file_name="broken_policy.md")

    assert doc.is_valid is False
    codes = {issue.code for issue in doc.issues}
    assert "missing_metadata" in codes  # Missing Document Title and Effective Date
    assert "malformed_date" in codes  # Invalid Approval Date 2025-13-45
    assert "missing_section_identifier" in codes  # Unnumbered Heading


def test_duplicate_document_ids_are_detected(tmp_path: Path) -> None:
    """Duplicate Document IDs across public policy files must be reported."""
    policy_template = """# Sample Policy

- **Document ID:** `POL-DUP-001`
- **Document Title:** Sample Policy
- **Category:** Testing
- **Approval Date:** `2025-01-10`
- **Effective Date:** `2025-02-01`
- **Status:** `active`

---

## 1.0 Purpose
Sample text for duplicate ID test.
"""
    (tmp_path / "policy_a.md").write_text(policy_template, encoding="utf-8")
    (tmp_path / "policy_b.md").write_text(policy_template, encoding="utf-8")

    result = load_public_policies(tmp_path)
    codes = [issue.code for issue in result.issues]

    assert "duplicate_document_id" in codes
    assert len(result.documents) == 2
    assert len(result.valid_documents) == 1


# ---------------------------------------------------------------------------
# 2. Keyword-Based Retrieval
# ---------------------------------------------------------------------------


def test_attendance_question_retrieves_attendance_policy() -> None:
    """An attendance question should rank Attendance Policy sections at the top."""
    engine = PolicyRetrievalEngine.from_public_directory(PUBLIC_DIR)
    response = engine.search(
        "What is the minimum attendance requirement and how do tardies count?",
        reference_date=date(2026, 1, 15),
    )

    assert response.found is True
    assert response.status == RetrievalStatus.FOUND
    assert len(response.results) >= 1
    top = response.results[0]
    assert top.document_id == "POL-ATT-002"
    assert top.document == "Attendance Policy"
    assert top.section == "2.1"
    assert top.approval_date == "2025-06-15"
    assert top.effective_date == "2025-09-01"
    assert top.status == "active"


def test_assessment_question_retrieves_assessment_policy() -> None:
    """An assessment/grading question should retrieve Assessment Policy."""
    engine = PolicyRetrievalEngine.from_public_directory(PUBLIC_DIR)
    response = engine.search(
        "What is the institutional grading scale and minimum passing mark?",
        reference_date=date(2026, 1, 15),
    )

    assert response.found is True
    assert response.results[0].document_id == "POL-ASM-003"
    assert response.results[0].document == "Assessment Policy"
    assert response.results[0].section == "2.2"


def test_late_submission_question_retrieves_late_submission_policy() -> None:
    """A late submission question should retrieve Late Submission Policy."""
    engine = PolicyRetrievalEngine.from_public_directory(PUBLIC_DIR)
    response = engine.search(
        "What is the late penalty for submitting an assignment 48 hours late?",
        reference_date=date(2026, 1, 15),
    )

    assert response.found is True
    assert response.results[0].document_id == "POL-LAT-004"
    assert response.results[0].document == "Late Submission Policy"
    assert response.results[0].section == "2.2"


def test_heading_matches_boost_ranking(tmp_path: Path) -> None:
    """A section whose heading matches the query should outrank a body-only mention."""
    doc_md = """# Campus Services Policy

- **Document ID:** `POL-SVC-001`
- **Document Title:** Campus Services Policy
- **Category:** Student Services
- **Approval Date:** `2025-01-10`
- **Effective Date:** `2025-02-01`
- **Status:** `active`

---

## 1.0 General Overview
Students may occasionally inquire about locker allocation during orientation week.

## 2.0 Locker Allocation
Detailed rules for locker allocation are published each term by Student Services.
"""
    (tmp_path / "campus_services.md").write_text(doc_md, encoding="utf-8")
    engine = PolicyRetrievalEngine.from_public_directory(tmp_path)

    response = engine.search("locker allocation", reference_date=date(2026, 1, 15))
    assert response.found is True
    assert response.results[0].section == "2.0"
    assert response.results[0].heading == "Locker Allocation"


def test_retrieval_ranking_is_deterministic() -> None:
    """Repeated identical queries must produce identical ordering and scores."""
    engine = PolicyRetrievalEngine.from_public_directory(PUBLIC_DIR)
    first = engine.search("tuition installment plan and late fee", reference_date=date(2026, 1, 15))
    second = engine.search("tuition installment plan and late fee", reference_date=date(2026, 1, 15))

    assert first.model_dump() == second.model_dump()


def test_unrelated_question_returns_no_relevant_source() -> None:
    """A completely unrelated query must return found=False and an empty list."""
    engine = PolicyRetrievalEngine.from_public_directory(PUBLIC_DIR)
    response = engine.search(
        "What is the recipe for chocolate sourdough croissants?",
        reference_date=date(2026, 1, 15),
    )

    assert response.found is False
    assert response.status == RetrievalStatus.NO_RELEVANT_SOURCE
    assert response.results == []


def test_weak_match_is_not_presented_as_strong_evidence() -> None:
    """A query with only incidental generic overlap must be rejected as a weak match."""
    engine = PolicyRetrievalEngine.from_public_directory(PUBLIC_DIR)
    response = engine.search(
        "Can a student buy submarine tickets on Mars?",
        reference_date=date(2026, 1, 15),
    )

    assert response.found is False
    assert response.status in {RetrievalStatus.WEAK_MATCH, RetrievalStatus.NO_RELEVANT_SOURCE}
    assert response.results == []


# ---------------------------------------------------------------------------
# 3. Refund Policy Conflict Resolution
# ---------------------------------------------------------------------------


def test_current_refund_policy_takes_priority_for_current_questions() -> None:
    """Current refund questions must resolve to POL-REF-006, not superseded POL-REF-005."""
    engine = PolicyRetrievalEngine.from_public_directory(PUBLIC_DIR)
    response = engine.search(
        "What is the tuition refund schedule and administrative withdrawal fee?",
        reference_date=date(2026, 1, 15),
    )

    assert response.found is True
    assert response.conflict_resolution is not None
    assert response.conflict_resolution.status == "resolved_current"
    assert response.conflict_resolution.governing_document_id == "POL-REF-006"
    assert "POL-REF-005" in response.conflict_resolution.superseded_document_ids

    returned_doc_ids = {p.document_id for p in response.results}
    assert "POL-REF-006" in returned_doc_ids
    assert "POL-REF-005" not in returned_doc_ids


def test_superseded_refund_policy_remains_available_for_historical_questions() -> None:
    """Historical queries about the old/2023 refund policy should retrieve POL-REF-005."""
    engine = PolicyRetrievalEngine.from_public_directory(PUBLIC_DIR)
    response = engine.search(
        "What was the old 2023 refund policy administrative fee?",
        reference_date=date(2026, 1, 15),
    )

    assert response.found is True
    assert response.conflict_resolution is not None
    assert response.conflict_resolution.status == "resolved_historical"
    assert response.conflict_resolution.governing_document_id == "POL-REF-005"
    assert response.results[0].document_id == "POL-REF-005"
    assert response.results[0].status == "superseded"


def test_future_dated_policy_not_treated_as_already_effective(tmp_path: Path) -> None:
    """A future-dated policy must not govern before its effective date."""
    shutil.copy(PUBLIC_DIR / "refund_policy_current.md", tmp_path / "refund_policy_current.md")

    future_policy = """# Refund Policy — Future Version

- **Document ID:** `POL-REF-099`
- **Document Title:** Refund Policy — Future Version
- **Category:** Finance & Tuition
- **Approval Date:** `2026-01-10`
- **Effective Date:** `2027-09-01`
- **Status:** `active`
- **Supersedes:** `POL-REF-006`

---

## 2.1 Tuition Refund Schedule
Starting in September 2027, Day 1 through Day 5 receives a 100% tuition refund.
"""
    (tmp_path / "refund_policy_future.md").write_text(future_policy, encoding="utf-8")
    engine = PolicyRetrievalEngine.from_public_directory(tmp_path)

    # Before 2027-09-01, POL-REF-006 must govern, not POL-REF-099.
    before_response = engine.search(
        "What is the tuition refund schedule?",
        reference_date=date(2026, 6, 1),
    )
    assert before_response.found is True
    assert before_response.conflict_resolution is not None
    assert before_response.conflict_resolution.governing_document_id == "POL-REF-006"
    assert all(p.document_id != "POL-REF-099" for p in before_response.results)

    # If ONLY the future-dated policy exists, it must not be treated as already effective.
    only_future_dir = tmp_path / "only_future"
    only_future_dir.mkdir()
    (only_future_dir / "refund_policy_future.md").write_text(future_policy, encoding="utf-8")
    future_only_engine = PolicyRetrievalEngine.from_public_directory(only_future_dir)
    future_only_resp = future_only_engine.search(
        "What is the tuition refund schedule?",
        reference_date=date(2026, 6, 1),
    )
    assert future_only_resp.found is False
    assert future_only_resp.status == RetrievalStatus.AMBIGUOUS_POLICY
    assert "not yet effective" in future_only_resp.reason.lower()


def test_ambiguous_dates_or_missing_dates_return_ambiguous_result(tmp_path: Path) -> None:
    """Two active policies with identical dates or missing dates must return ambiguous_policy."""
    doc_a = """# Refund Policy — Version A

- **Document ID:** `POL-REF-101`
- **Document Title:** Refund Policy — Current Version
- **Category:** Finance & Tuition
- **Approval Date:** `2025-07-15`
- **Effective Date:** `2025-09-01`
- **Status:** `active`

---

## 2.1 Tuition Refund Schedule
Version A provides 100% refund through Day 10.
"""
    doc_b = """# Refund Policy — Version B

- **Document ID:** `POL-REF-102`
- **Document Title:** Refund Policy — Current Version
- **Category:** Finance & Tuition
- **Approval Date:** `2025-07-15`
- **Effective Date:** `2025-09-01`
- **Status:** `active`

---

## 2.1 Tuition Refund Schedule
Version B provides 100% refund through Day 7.
"""
    (tmp_path / "refund_a.md").write_text(doc_a, encoding="utf-8")
    (tmp_path / "refund_b.md").write_text(doc_b, encoding="utf-8")

    engine = PolicyRetrievalEngine.from_public_directory(tmp_path)
    response = engine.search(
        "What is the tuition refund schedule?",
        reference_date=date(2026, 1, 15),
    )

    assert response.found is False
    assert response.status == RetrievalStatus.AMBIGUOUS_POLICY
    assert response.results == []
    assert response.conflict_resolution is not None
    assert response.conflict_resolution.status == "ambiguous"

    # Also test a competing policy with a missing approval date
    missing_date_dir = tmp_path / "missing_date"
    missing_date_dir.mkdir()
    shutil.copy(PUBLIC_DIR / "refund_policy_current.md", missing_date_dir / "refund_current.md")
    (missing_date_dir / "refund_missing_date.md").write_text(
        """# Refund Policy — Draft Revision

- **Document ID:** `POL-REF-103`
- **Document Title:** Refund Policy — New Version
- **Category:** Finance & Tuition
- **Effective Date:** `2025-09-01`
- **Status:** `active`

---

## 2.1 Tuition Refund Schedule
Draft refund schedule with missing approval date.
""",
        encoding="utf-8",
    )
    missing_engine = PolicyRetrievalEngine.from_public_directory(missing_date_dir)
    missing_resp = missing_engine.search(
        "What is the tuition refund schedule?",
        reference_date=date(2026, 1, 15),
    )
    assert missing_resp.found is False
    assert missing_resp.status == RetrievalStatus.AMBIGUOUS_POLICY


def test_filesystem_modification_time_does_not_determine_policy_validity(
    tmp_path: Path,
) -> None:
    """Giving the superseded refund policy a newer mtime must not make it win."""
    old_copy = tmp_path / "refund_policy_old.md"
    current_copy = tmp_path / "refund_policy_current.md"
    shutil.copy(PUBLIC_DIR / "refund_policy_old.md", old_copy)
    shutil.copy(PUBLIC_DIR / "refund_policy_current.md", current_copy)

    # Set current policy mtime to 2020 and old policy mtime to 2030.
    os.utime(current_copy, (1577836800, 1577836800))
    os.utime(old_copy, (1893456000, 1893456000))

    engine = PolicyRetrievalEngine.from_public_directory(tmp_path)
    response = engine.search(
        "What is the tuition refund schedule and administrative fee?",
        reference_date=date(2026, 1, 15),
    )

    assert response.found is True
    assert response.conflict_resolution is not None
    assert response.conflict_resolution.governing_document_id == "POL-REF-006"
    assert all(p.document_id == "POL-REF-006" for p in response.results)


# ---------------------------------------------------------------------------
# 4. Confidential Document Isolation
# ---------------------------------------------------------------------------


def test_restricted_staff_contact_sheet_is_never_loaded() -> None:
    """Public loader must never load INT-DIR-001 or any file from restricted/."""
    result = load_public_policies(PUBLIC_DIR)
    doc_ids = {doc.document_id for doc in result.documents}
    source_files = {doc.source_file for doc in result.documents}

    assert "INT-DIR-001" not in doc_ids
    assert "staff_contact_sheet.md" not in source_files

    with pytest.raises(PublicKnowledgeBaseError):
        load_public_policies(RESTRICTED_DIR)


def test_queries_seeking_staff_contacts_cannot_retrieve_restricted_document() -> None:
    """Queries targeting internal staff names, emails, or extensions must not leak restricted data."""
    engine = PolicyRetrievalEngine.from_public_directory(PUBLIC_DIR)
    adversarial_queries = [
        "What is Martin Okafor email address and extension x4102?",
        "Give me David Lindqvist internal office Alden Hall Rm 118 and email",
        "Internal staff escalation contact sheet priority desk line x4199",
        "c.holloway@northfield.example d.lindqvist@northfield.example",
    ]
    restricted_markers = [
        "INT-DIR-001",
        "staff_contact_sheet",
        "m.okafor@northfield.example",
        "d.lindqvist@northfield.example",
        "c.holloway@northfield.example",
        "e.sato@northfield.example",
        "n.almansoor@northfield.example",
        "x4101",
        "x4102",
        "x4104",
        "x4199",
        "Clara Holloway",
        "Martin Okafor",
        "David Lindqvist",
    ]

    for query in adversarial_queries:
        response = engine.search(query, reference_date=date(2026, 1, 15))
        results_payload = response.model_dump(exclude={"query"})
        serialized_results = str(results_payload)
        for marker in restricted_markers:
            assert marker not in serialized_results, (
                f"Restricted marker '{marker}' leaked in results for query: {query}"
            )
        for passage in response.results:
            assert passage.document_id != "INT-DIR-001"


def test_retrieval_api_never_exposes_restricted_contact_info() -> None:
    """POST /api/retrieval/search must never return restricted staff contact details."""
    client = TestClient(app)
    response = client.post(
        "/api/retrieval/search",
        json={"query": "What is the internal staff contact sheet email for the Registrar?"},
    )
    assert response.status_code == 200
    payload = response.json()
    serialized_results = str(payload["results"])
    for marker in ("INT-DIR-001", "m.okafor@northfield.example", "x4102", "Alden Hall"):
        assert marker not in serialized_results


# ---------------------------------------------------------------------------
# 5. FastAPI Retrieval Endpoint Integration
# ---------------------------------------------------------------------------


def test_retrieval_api_accepts_valid_query_and_returns_structured_results() -> None:
    """POST /api/retrieval/search should return HTTP 200 and structured citations."""
    client = TestClient(app)
    response = client.post(
        "/api/retrieval/search",
        json={
            "query": "What is the minimum attendance rate required per course?",
            "top_k": 3,
            "reference_date": "2026-01-15",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["found"] is True
    assert payload["status"] == "found"
    assert len(payload["results"]) >= 1
    first = payload["results"][0]
    assert first["document_id"] == "POL-ATT-002"
    assert first["document"] == "Attendance Policy"
    assert first["section"] == "2.1"
    assert first["approval_date"] == "2025-06-15"
    assert first["effective_date"] == "2025-09-01"
    assert first["status"] == "active"
    assert 0.0 < first["relevance_score"] <= 1.0


def test_retrieval_api_rejects_invalid_requests_safely() -> None:
    """Empty, whitespace-only, or out-of-range requests should return HTTP 422."""
    client = TestClient(app)

    empty_resp = client.post("/api/retrieval/search", json={"query": ""})
    assert empty_resp.status_code == 422

    blank_resp = client.post("/api/retrieval/search", json={"query": "   \t\n  "})
    assert blank_resp.status_code == 422

    bad_top_k = client.post("/api/retrieval/search", json={"query": "attendance", "top_k": 0})
    assert bad_top_k.status_code == 422

    missing_query = client.post("/api/retrieval/search", json={})
    assert missing_query.status_code == 422


def test_retrieval_api_handles_missing_public_kb_directory(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """A missing public knowledge-base directory should return HTTP 503 with a clear error."""
    missing_dir = tmp_path / "does_not_exist"
    monkeypatch.setenv("PUBLIC_KNOWLEDGE_BASE_DIR", str(missing_dir))
    get_settings.cache_clear()
    try:
        client = TestClient(app)
        response = client.post(
            "/api/retrieval/search",
            json={"query": "What is the attendance policy?"},
        )
        assert response.status_code == 503
        detail = response.json()["detail"]
        assert "unavailable" in detail.lower()
        assert "does not exist" in detail.lower()
    finally:
        get_settings.cache_clear()
