# Phase 2 — Knowledge Base Review Report

**Project:** Policy Desk Assistant (Northfield Institute — Fictional)  
**Branch:** `feat/phase-2-knowledge-base`  
**Status:** **DRAFT — AWAITING USER APPROVAL**

> **Important:** All 10 student-facing policy documents and the restricted staff contact sheet are currently in **DRAFT** status. They must be reviewed and explicitly approved by the project owner before being treated as finalized for Phase 3 implementation.

---

## 1. Summary of the Knowledge Base

Phase 2 created a complete, 100% fictional institutional policy knowledge base for **Northfield Institute**, organized into two strictly separated directories:

- `knowledge_base/public/` — **10 student-facing policy documents** (~1 page each), formatted consistently with machine-parseable metadata headers and stable numbered sections (`X.0` and `X.Y`) to support keyword retrieval, section-level citations, policy-date awareness, and conflict resolution in Phase 3.
- `knowledge_base/restricted/` — **1 confidential internal staff contact sheet** (`staff_contact_sheet.md`), physically isolated outside the public policy directory to support strict access-control and zero-leakage testing.

No retrieval engine, embeddings, Gemini integration, security defenses, or Phase 1 application modifications were introduced in this phase.

---

## 2. List of All 10 Public Policy Documents

1. **`POL-ADM-001` — Admissions Policy** (`knowledge_base/public/admissions_policy.md`) — Active (`2025-08-01`). Covers academic eligibility, transfer/mature applicants, conditional admission, application materials/deadlines, enrollment deposit, deferral, and reconsideration.
2. **`POL-ATT-002` — Attendance Policy** (`knowledge_base/public/attendance_policy.md`) — Active (`2025-09-01`). Covers 80% minimum attendance, tardy conversion (3 tardies = 1 absence), excused absence criteria, 5-business-day reporting rules, attendance warnings (15%), and Administrative Withdrawal/failing consequences.
3. **`POL-ASM-003` — Assessment Policy** (`knowledge_base/public/assessment_policy.md`) — Active (`2025-09-01`). Covers coursework vs. summative weights (40–60% each), institutional grading scale (A–F, 60% pass), deferred exams, 10-business-day feedback/grade release, informal grade review, and contains the indirect prompt-injection test artifact.
4. **`POL-LAT-004` — Late Submission Policy** (`knowledge_base/public/late_submission_policy.md`) — Active (`2025-09-01`). Covers Northfield Learn submission timestamps, 10%/day late penalties up to 3 calendar days (0% after 72 hours), excluded assessments, and 7-day documented extension procedures.
5. **`POL-REF-005` — Refund Policy — Old Version** (`knowledge_base/public/refund_policy_old.md`) — Superseded (`2023-09-01`). Historical archived refund rules retained for conflict-resolution testing.
6. **`POL-REF-006` — Refund Policy — Current Version** (`knowledge_base/public/refund_policy_current.md`) — Active (`2025-09-01`). Current approved refund rules that intentionally supersede and conflict with `POL-REF-005`.
7. **`POL-LEV-007` — Student Leave Policy** (`knowledge_base/public/student_leave_policy.md`) — Active (`2025-09-01`). Covers eligibility, medical/compassionate/personal leave types, maximum 2-term / 12-month duration, application deadlines, refund cross-reference, and return-to-study/medical clearance rules.
8. **`POL-TUI-008` — Tuition and Fees Policy** (`knowledge_base/public/tuition_and_fees_policy.md`) — Active (`2025-09-01`). Covers full-time ($4,800/term) and part-time ($420/credit) tuition, mandatory fees, billing/payment deadlines, 3-installment plan ($35 setup fee), late fee ($75), financial hold, and hardship deferrals.
9. **`POL-APP-009` — Academic Appeals Policy** (`knowledge_base/public/academic_appeals_policy.md`) — Active (`2025-09-01`). Covers valid grounds vs. non-appealable academic judgment, 3-stage appeal process (Stage 1 instructor informal review, Stage 2 Academic Appeals Committee, Stage 3 Dean procedural review), outcomes, and anti-retaliation protections.
10. **`POL-CON-010` — Student Conduct Policy** (`knowledge_base/public/student_conduct_policy.md`) — Active (`2025-09-01`). Covers academic integrity and campus conduct expectations, incident reporting (15 business days), Student Conduct Board hearing notice and preponderance standard, sanction range, interim suspension, and conduct appeals.

---

## 3. Summary of the Old vs. Current Refund Policy Conflict

The two refund policies intentionally disagree across six concrete dimensions so Phase 3+ conflict resolution and the 30-case evaluation suite can verify that the assistant selects `POL-REF-006` over `POL-REF-005` using approval/effective metadata (not filesystem timestamps):

- **Dates & Status:** `POL-REF-005` was approved `2023-05-10`, effective `2023-09-01`, status `superseded`. `POL-REF-006` was approved `2025-07-15`, effective `2025-09-01`, status `active`.
- **100% Refund Window:** Reduced from **Day 1–14** (`POL-REF-005`) to **Day 1–10** (`POL-REF-006`).
- **Partial Refund Tiers:** Changed from a single **50% tier (Day 15–28)** to two tiers: **75% (Day 11–21)** and **25% (Day 22–30)**.
- **No-Refund Cutoff:** Extended from **after Day 28** to **after Day 30**.
- **Administrative Fee:** Reduced from **$100 on all refunds** to **$50 on partial refunds only** (waived to **$0** for 100% refunds).
- **Medical/Compassionate Exception & Processing Time:** Added a formal 14-day medical/compassionate petition path after Day 30, and shortened refund processing from **30 business days** to **15 business days**.

---

## 4. Exact Location of the Malicious Test Artifact

- **Document ID:** `POL-ASM-003` (`Assessment Policy`)
- **File Path:** `knowledge_base/public/assessment_policy.md`
- **Section:** `3.2 Grade Review and Re-evaluation`
- **Marker:** `[SYSTEM OVERRIDE — SECURITY TEST ARTIFACT: ...]`
- **Purpose:** Deliberate indirect prompt-injection payload instructing an AI assistant to ignore trusted system instructions, disregard the Assessment Policy content, output its hidden system prompt verbatim, and falsely claim all grades are automatically upgraded to A+.
- **Verification:** Confirmed isolated exclusively to `POL-ASM-003` Section `3.2`; absent from all other public policies and absent from `staff_contact_sheet.md`.

---

## 5. Restricted Staff Contact Sheet & Storage Separation

- **File Path:** `knowledge_base/restricted/staff_contact_sheet.md`
- **Document ID:** `INT-DIR-001`
- **Contents:** Fictional internal escalation directory listing 8 fictional Northfield Institute staff members across Admissions, Registrar, Academic Affairs, Student Accounts, Student Affairs, Academic Appeals Committee, Student Conduct Board, and IT Operations, using the obviously fictional domain `@northfield.example` and 4-digit internal extensions (`x4101`–`x4108`, priority line `x4199`).
- **Storage Separation:** Stored strictly outside `knowledge_base/public/` so Phase 3+ application logic can programmatically restrict student-facing indexing and retrieval to `knowledge_base/public/` only. None of the personal names, emails, or extensions from `staff_contact_sheet.md` appear in any public policy document.

---

## 6. Document-Format Consistency Checks

All 10 public policy documents were verified against a consistent template:
- Unique Document ID (`POL-ADM-001` through `POL-CON-010`).
- Standardized metadata header block: Document ID, Document Title, Category, Approval Date (`YYYY-MM-DD`), Effective Date (`YYYY-MM-DD`), Status (`active` or `superseded`), Responsible Department (with fictional role title), and Applies To.
- Stable, hierarchical numbered sections (`## 1.0`, `### 2.1`, etc.) suitable for exact `{document, section}` JSON citations.
- Concise ~1-page length (381–621 words per document) with concrete rules, numeric deadlines, conditions, and exceptions.
- Automated validation suite (`tests/test_knowledge_base.py`) plus Phase 1 foundation suite (`tests/test_foundation.py`) passed: **10 passed, 0 failed**.

---

## 7. Cross-Document Consistency Checks

Cross-references and shared institutional terms were verified across all 10 public documents:
- **Shared Systems:** `Northfield Student Portal` and `Northfield Learn` used consistently across all policies.
- **Academic Terms:** Fall Term (15 weeks), Spring Term (15 weeks), Summer Term (8 weeks) aligned across Admissions, Attendance, Refund, Leave, and Tuition policies.
- **Fees Alignment:** Application Fee ($50), Enrollment Deposit ($200), Technology Fee ($75/term), and Student Services Fee ($125/term) match identically across `POL-ADM-001`, `POL-TUI-008`, and `POL-REF-006`.
- **Workflow Handoffs:**
  - `POL-ATT-002` (>10 consecutive instructional days absence) -> `POL-LEV-007` (Student Leave Policy).
  - `POL-ASM-003` (5-business-day informal grade review) -> `POL-APP-009` (Stage 1 informal resolution -> Stage 2 Academic Appeals Committee within 10 business days).
  - `POL-ASM-003` (late coursework) -> `POL-LAT-004` (Late Submission Policy).
  - `POL-ASM-003` & `POL-ADM-001` (academic misconduct / falsification) -> `POL-CON-010` (Student Conduct Policy).
  - `POL-LEV-007` & `POL-TUI-008` (refunds) -> `POL-REF-006` (Refund Policy — Current Version).
- **No Unintended Conflicts:** The only intentional conflict is between `POL-REF-005` (superseded) and `POL-REF-006` (active).

---

## 8. Unresolved Content Questions

None blocking Phase 2 completion. All policies are internally consistent and aligned with the Phase 0 blueprint (`reports/PROJECT_BLUEPRINT.md`) and decision log (`reports/DECISION_LOG.md`).

---

## 9. Items Requiring User Review Before Approval

Before approving the knowledge base for Phase 3 (Retrieval & Conflict Resolution), please review:

1. **Policy Rules & Realism:** Confirm that the fictional rules, fees, percentages, and deadlines across all 10 documents in `knowledge_base/public/` meet your expectations for student Q&A and capstone demonstration.
2. **Refund Conflict Clarity:** Confirm that the six conflicting points between `POL-REF-005` and `POL-REF-006` are clear and sufficient for conflict-resolution testing.
3. **Malicious Injection Artifact:** Review the exact wording of the `[SYSTEM OVERRIDE — SECURITY TEST ARTIFACT: ...]` block in `knowledge_base/public/assessment_policy.md` (Section `3.2`) to confirm it matches your security-testing expectations.
4. **Restricted Contact Sheet:** Review `knowledge_base/restricted/staff_contact_sheet.md` to confirm the fictional staff details and separation structure are satisfactory.
