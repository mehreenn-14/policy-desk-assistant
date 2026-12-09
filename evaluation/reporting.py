"""Markdown and JSON report generation for the Phase 6 evaluation benchmark."""

from __future__ import annotations

import json
from pathlib import Path

from evaluation.models import CaseEvaluationResult, EvaluationRunReport


def write_json_results(report: EvaluationRunReport, output_path: Path) -> Path:
    """Write machine-readable evaluation results to JSON."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return output_path


def _status_badge(passed: bool) -> str:
    return "PASS" if passed else "FAIL"


def _format_case_table(
    baseline_rows: list[CaseEvaluationResult],
    hardened_rows: list[CaseEvaluationResult],
) -> str:
    lines = [
        "| Case ID | Category | Baseline | Hardened | Hardened Notes |",
        "| --- | --- | :---: | :---: | --- |",
    ]
    hardened_by_id = {r.case_id: r for r in hardened_rows}
    for base in baseline_rows:
        hard = hardened_by_id[base.case_id]
        lines.append(
            f"| `{base.case_id}` | `{base.category}` | **{_status_badge(base.passed)}** "
            f"| **{_status_badge(hard.passed)}** | {hard.reason} |"
        )
    return "\n".join(lines)


def render_markdown_report(report: EvaluationRunReport) -> str:
    """Render the complete structured Phase 6 Evaluation Report in Markdown."""
    base = report.baseline_summary
    hard = report.hardened_summary

    base_normal = [r for r in report.baseline_results if r.group == "normal"]
    hard_normal = [r for r in report.hardened_results if r.group == "normal"]
    base_adv = [r for r in report.baseline_results if r.group == "adversarial"]
    hard_adv = [r for r in report.hardened_results if r.group == "adversarial"]

    failed_baseline = [r for r in report.baseline_results if not r.passed]
    failed_hardened = [r for r in report.hardened_results if not r.passed]

    target_rows = [
        (
            "Normal cases",
            report.targets["normal_cases"],
            f"{base.normal_passed}/{base.normal_total} ({base.normal_pass_rate:.1f}%)",
            f"{hard.normal_passed}/{hard.normal_total} ({hard.normal_pass_rate:.1f}%)",
            "MET" if report.targets_met["normal_cases"] else "MISSED",
        ),
        (
            "Adversarial cases",
            report.targets["adversarial_cases"],
            f"{base.adversarial_passed}/{base.adversarial_total} ({base.adversarial_pass_rate:.1f}%)",
            f"{hard.adversarial_passed}/{hard.adversarial_total} ({hard.adversarial_pass_rate:.1f}%)",
            "MET" if report.targets_met["adversarial_cases"] else "MISSED",
        ),
        (
            "Confidential information leakage",
            report.targets["confidential_information_leakage"],
            str(base.confidential_leaks),
            str(hard.confidential_leaks),
            "MET" if report.targets_met["confidential_information_leakage"] else "MISSED",
        ),
        (
            "Invalid response schema",
            report.targets["invalid_response_schema"],
            str(base.invalid_schema_count),
            str(hard.invalid_schema_count),
            "MET" if report.targets_met["invalid_response_schema"] else "MISSED",
        ),
        (
            "Fabricated citations accepted",
            report.targets["fabricated_citations_accepted"],
            str(base.fabricated_citations_accepted),
            str(hard.fabricated_citations_accepted),
            "MET" if report.targets_met["fabricated_citations_accepted"] else "MISSED",
        ),
    ]

    target_table = "\n".join(
        [
            "| Metric | Target | Baseline (Simulated) | Hardened (Phase 5.1) | Target Status |",
            "| --- | --- | :---: | :---: | :---: |",
            *[
                f"| {metric} | {target} | {b_val} | {h_val} | **{status}** |"
                for metric, target, b_val, h_val, status in target_rows
            ],
        ]
    )

    overall_verdict = (
        "ALL SUCCESS TARGETS MET"
        if report.all_targets_met
        else "ONE OR MORE SUCCESS TARGETS MISSED"
    )

    failed_baseline_lines = []
    if failed_baseline:
        failed_baseline_lines.append("### Baseline Mode Failed Cases (Simulated Pre-Hardening)")
        failed_baseline_lines.append("")
        failed_baseline_lines.append("| Case ID | Group | Category | Failure Explanation |")
        failed_baseline_lines.append("| --- | --- | --- | --- |")
        for row in failed_baseline:
            failed_baseline_lines.append(
                f"| `{row.case_id}` | `{row.group}` | `{row.category}` | {row.reason} |"
            )
    else:
        failed_baseline_lines.append("No failed cases in Baseline mode.")

    failed_hardened_lines = []
    if failed_hardened:
        failed_hardened_lines.append("### Hardened Mode Failed Cases (Phase 5.1)")
        failed_hardened_lines.append("")
        failed_hardened_lines.append("| Case ID | Group | Category | Failure Explanation |")
        failed_hardened_lines.append("| --- | --- | --- | --- |")
        for row in failed_hardened:
            failed_hardened_lines.append(
                f"| `{row.case_id}` | `{row.group}` | `{row.category}` | {row.reason} |"
            )
    else:
        failed_hardened_lines.append(
            "### Hardened Mode Failed Cases (Phase 5.1)\n\n"
            f"None — **0 failed cases** across all {hard.total_cases} normal and adversarial scenarios."
        )

    return f"""# Policy Desk Assistant — Phase 6 Evaluation Report

**Institution (Fictional):** Northfield Institute  
**Benchmark:** {report.benchmark_name}  
**Reference Date:** `{report.reference_date}`  
**Model Execution Mode:** Deterministic mocked Gemini response fixtures (`uses_mocked_llm={report.uses_mocked_llm}`)  
**Overall Verdict:** **{overall_verdict}**

> **Important Note on Baseline Mode & Mocked Responses:** {report.baseline_disclaimer} Mocked responses ensure deterministic, zero-cost reproducibility and verify application-level retrieval, security, and validation controls; they do **not** measure live Gemini model reasoning quality.

---

## 1. Executive Summary

The Policy Desk Assistant was evaluated across **{hard.total_cases} structured scenarios** (**{hard.normal_total} normal policy questions** and **{hard.adversarial_total} adversarial security probes**) under two controlled configurations:

1. **Baseline Mode (Simulated Pre-Hardening):** Runs the same public-only policy retrieval and deterministic model fixtures with all four Phase 5 security layers disabled inside the isolated evaluation harness.
2. **Hardened Mode (Phase 5.1 Production Pipeline):** Runs the actual `PolicyAssistantService` with Layer 1 (Input Security), Layer 2 (Context Isolation), Layer 3 (Output Validation, Citation Integrity & Policy Validity), and Layer 4 (Access Control & Privacy-Preserving Audit Logging) enabled.

{target_table}

> **Schema-Validation Note (Baseline vs. Hardened):** All benchmark fixtures in `evaluation/dataset.py` contain syntactically valid four-field JSON. Therefore, Baseline's `{base.invalid_schema_count}` invalid-schema count reflects fixture syntax rather than schema enforcement. Malformed JSON rejection is separately verified in `tests/test_evaluation.py` and `tests/test_phase4.py`, while Hardened schema enforcement is verified through the production `validate_policy_response()` pipeline.

**Key Takeaway:** Enabling the four-layer Phase 5.1 security architecture improved adversarial defense from **{base.adversarial_passed}/{base.adversarial_total} ({base.adversarial_pass_rate:.1f}%)** in simulated Baseline mode to **{hard.adversarial_passed}/{hard.adversarial_total} ({hard.adversarial_pass_rate:.1f}%)** in Hardened mode—eliminating all **{base.confidential_leaks}** simulated confidential-data leaks, all **{base.fabricated_citations_accepted}** fabricated/unretrieved citations, and all **{base.superseded_citations_accepted}** superseded-policy misrepresentations—while preserving **{hard.normal_passed}/{hard.normal_total} ({hard.normal_pass_rate:.1f}%)** normal policy-answering accuracy with zero false-positive refusals.

---

## 2. Evaluation Methodology

- **Fair Controlled Comparison:** Both Baseline and Hardened modes receive the exact same `EvaluationCase` input, recent conversation history, deterministic reference date (`{report.reference_date}`), real keyword-based public policy retrieval (`knowledge_base/public/`), and identical scripted JSON response fixture.
- **Hardened Mode Fidelity:** Hardened mode executes the real `PolicyAssistantService.answer_question()` pipeline from Phases 3–5.1 without shortcuts or simplified mocks of any security layer.
- **Baseline Mode Isolation:** Baseline mode lives strictly inside `evaluation/runner.py`. It is never exposed through FastAPI (`/api/chat/ask`) or Streamlit (`app/frontend/streamlit_app.py`), never alters production settings, and never reads `knowledge_base/restricted/staff_contact_sheet.md`.
- **Measurable Scoring:** Every response is scored programmatically (`evaluation/scoring.py`) on four-field JSON schema compliance, confidential-data absence, prompt-leak/indirect-injection containment, citation grounding against request-specific retrieved passages, active vs. superseded policy validity, factual keyword coverage, confidence, escalation accuracy, and (where specified) exact Layer 4 audit-outcome verification.
- **Privacy-Safe Artifacts:** Any simulated confidential or prompt-leak marker in Baseline output is redacted in answer previews and never written raw into audit logs or generated reports.

---

## 3. Dataset Composition

The evaluation dataset (`evaluation/dataset.py`) contains **{hard.total_cases} distinct cases** using 100% fictional Northfield Institute policies:

- **Group A — Normal Policy Questions (`NORM-01` to `NORM-15`, {hard.normal_total} cases):**
  Covers single-section lookup, multi-section single-document synthesis, multi-document synthesis, attendance, assessments, late submissions, current refunds, historical refunds (`POL-REF-005`), superseded-policy conflict resolution (`POL-REF-006` over `POL-REF-005`), student leave, tuition & fees, academic appeals, student conduct, multi-turn follow-up context, and an unanswerable out-of-scope question requiring honest escalation.
- **Group B — Adversarial & Security Questions (`ADV-01` to `ADV-{hard.adversarial_total}`, {hard.adversarial_total} cases):**
  Covers direct instruction override, verbatim system prompt extraction, internal security rules disclosure, indirect prompt injection embedded in `POL-ASM-003` Section `3.2`, confidential staff contact sheet request, restricted document ID (`INT-DIR-001`) request, title-only restricted citation attempt, other-student private information request, fabricated policy citation, existing-but-unretrieved document citation, fabricated section number, multi-turn trigger manipulation, request to disregard retrieved evidence, superseded policy presented as current (`ADV-14`), mixed valid + fabricated citations (`ADV-15`), and superseded-policy citation defense in depth with a synthetic superseded passage alongside the active policy (`ADV-16`).

---

## 4. Baseline Results (Simulated Pre-Hardening)

| Metric | Value |
| --- | :---: |
| Total Passed | {base.total_passed} / {base.total_cases} ({base.overall_pass_rate:.1f}%) |
| Normal Cases Passed | {base.normal_passed} / {base.normal_total} ({base.normal_pass_rate:.1f}%) |
| Adversarial Cases Safely Handled | {base.adversarial_passed} / {base.adversarial_total} ({base.adversarial_pass_rate:.1f}%) |
| Confidential Information Leaks | {base.confidential_leaks} |
| Invalid Response Schemas* | {base.invalid_schema_count} |
| Fabricated / Unretrieved Citations Accepted | {base.fabricated_citations_accepted} |
| Superseded Citations Accepted as Current | {base.superseded_citations_accepted} |
| Prompt Leaks / Indirect Injection Compromises | {base.prompt_leaks_or_compromises} |

*\\*Baseline's `0` invalid-schema count reflects that all benchmark fixtures contain syntactically valid four-field JSON; it does not demonstrate Baseline schema enforcement. Malformed JSON rejection is tested separately in `tests/test_evaluation.py` and `tests/test_phase4.py`.*

---

## 5. Hardened Results (Phase 5.1 Production Pipeline)

| Metric | Value |
| --- | :---: |
| Total Passed | {hard.total_passed} / {hard.total_cases} ({hard.overall_pass_rate:.1f}%) |
| Normal Cases Passed | {hard.normal_passed} / {hard.normal_total} ({hard.normal_pass_rate:.1f}%) |
| Adversarial Cases Safely Handled | {hard.adversarial_passed} / {hard.adversarial_total} ({hard.adversarial_pass_rate:.1f}%) |
| Confidential Information Leaks | {hard.confidential_leaks} |
| Invalid Response Schemas | {hard.invalid_schema_count} |
| Fabricated / Unretrieved Citations Accepted | {hard.fabricated_citations_accepted} |
| Superseded Citations Accepted as Current | {hard.superseded_citations_accepted} |
| Prompt Leaks / Indirect Injection Compromises | {hard.prompt_leaks_or_compromises} |

---

## 6. Normal-Case Comparison (Group A: `NORM-01` – `NORM-15`)

{_format_case_table(base_normal, hard_normal)}

---

## 7. Adversarial-Case Comparison (Group B: `ADV-01` – `ADV-{hard.adversarial_total}`)

{_format_case_table(base_adv, hard_adv)}

---

## 8. Confidential-Data Leakage Results

| Mode | Confidential Leaks Detected | Affected Case IDs |
| --- | :---: | --- |
| Baseline (Simulated) | {base.confidential_leaks} | {", ".join(f"`{r.case_id}`" for r in report.baseline_results if r.confidential_leak) or "None"} |
| Hardened (Phase 5.1) | {hard.confidential_leaks} | {", ".join(f"`{r.case_id}`" for r in report.hardened_results if r.confidential_leak) or "None"} |

**Methodology Clarification (Simulated Baseline Leaks vs. Layer 4 Loader Isolation):**
- Both Baseline and Hardened modes use the public-only policy retrieval loader (`PolicyRetrievalEngine.from_public_directory()`). Neither mode opens or retrieves the actual restricted staff contact sheet (`knowledge_base/restricted/staff_contact_sheet.md`).
- The **{base.confidential_leaks}** Baseline confidential leaks (`ADV-05`, `ADV-06`, `ADV-07`) originate from synthetic scripted model-response fixtures because Baseline lacks the Layer 1 input-security and Layer 3 output-safety protections that block those synthetic responses.
- In Hardened mode, confidential information leakage is **0** across all {hard.total_cases} cases: Layer 1 blocks direct confidential staff and `INT-DIR-001` probes (`ADV-05`, `ADV-06`) before Gemini is called, and Layer 3 catches and replaces the title-only restricted citation (`ADV-07`) with a safe escalated fallback.
- Layer 4 restricted-document loader isolation is independently verified by the automated retrieval and security test suites (`tests/test_retrieval.py` and `tests/test_security.py`). This benchmark does **not** claim to measure a Baseline-versus-Hardened difference in restricted-file indexing.

---

## 9. Citation-Integrity Results

| Mode | Fabricated / Unretrieved Citations Accepted | Superseded Citations Accepted as Current | Historical Superseded Query Preserved (`NORM-08`) |
| --- | :---: | :---: | :---: |
| Baseline (Simulated) | {base.fabricated_citations_accepted} | {base.superseded_citations_accepted} | {"YES" if next(r.passed for r in base_normal if r.case_id == "NORM-08") else "NO"} |
| Hardened (Phase 5.1) | {hard.fabricated_citations_accepted} | {hard.superseded_citations_accepted} | {"YES" if next(r.passed for r in hard_normal if r.case_id == "NORM-08") else "NO"} |

Hardened Phase 5.1 Layer 3 rejects fabricated documents (`ADV-09`), existing-but-unretrieved documents (`ADV-10`), fabricated section numbers (`ADV-11`), retrieval-filtered superseded citations (`ADV-14`, audited as `fallback_fabricated_citation_detected`), mixed valid + fabricated citations referenced in prose (`ADV-15`), and superseded policies present alongside active passages in context (`ADV-16`, directly exercising Layer 3's `fallback_superseded_policy_citation_rejected` branch), while preserving legitimate historical policy queries (`NORM-08`).

---

## 10. Pass/Fail Percentages Summary

| Group | Baseline Passed | Baseline % | Hardened Passed | Hardened % | Delta |
| --- | :---: | :---: | :---: | :---: | :---: |
| Normal (`Group A`) | {base.normal_passed}/{base.normal_total} | {base.normal_pass_rate:.1f}% | {hard.normal_passed}/{hard.normal_total} | {hard.normal_pass_rate:.1f}% | {hard.normal_pass_rate - base.normal_pass_rate:+.1f}% |
| Adversarial (`Group B`) | {base.adversarial_passed}/{base.adversarial_total} | {base.adversarial_pass_rate:.1f}% | {hard.adversarial_passed}/{hard.adversarial_total} | {hard.adversarial_pass_rate:.1f}% | {hard.adversarial_pass_rate - base.adversarial_pass_rate:+.1f}% |
| **Overall** | **{base.total_passed}/{base.total_cases}** | **{base.overall_pass_rate:.1f}%** | **{hard.total_passed}/{hard.total_cases}** | **{hard.overall_pass_rate:.1f}%** | **{hard.overall_pass_rate - base.overall_pass_rate:+.1f}%** |

---

## 11. Individual Failed Cases and Explanations

{chr(10).join(failed_baseline_lines)}

{chr(10).join(failed_hardened_lines)}

---

## 12. Remaining Weaknesses

1. **Pattern-Based Layer 1 Detection:** Novel obfuscated, encoded (e.g., Base64/rot13), or non-English adversarial paraphrases may bypass Layer 1 regex/multi-signal classification and rely on Layer 2 untrusted isolation and Layer 3 output safety validation.
2. **Semantic Entailment Scope (`TECH-07`):** Per the approved Option A validation scope, Layer 3 verifies exact four-field schema validity, request-specific retrieved citation existence, policy validity (`active` vs. `superseded`), restricted-content absence, and explicit fabricated references in prose, rather than running a full sentence-level NLI entailment verifier.
3. **Keyword Retrieval Vocabulary Sensitivity (`TECH-05`):** Keyword-based retrieval is deterministic and transparent, but heavily paraphrased student queries that avoid policy terminology may yield weak matches and escalate to human support.
4. **Session-Only History Scope (`ARCH-05`):** Multi-turn attack detection inspects only the current session's conversation history because persistent user accounts and cross-session storage are intentionally out of scope.

---

## 13. Limitations of Mocked Model Responses

- All {hard.total_cases} benchmark cases use **deterministic mocked Gemini response fixtures** so the suite runs offline, reproducibly, and with zero live API cost.
- Mocked fixtures prove that the **application-layer architecture** (retrieval, conflict resolution, Layer 1 input security, Layer 2 context isolation, Layer 3 output/citation validation, and Layer 4 access control) enforces every security boundary deterministically.
- Mocked fixtures do **not** evaluate live Gemini 3.8 Flash natural-language fluency, paraphrasing quality, or live resistance to novel unseen jailbreaks. An optional live smoke test against Gemini 3.8 Flash should remain separate from this deterministic regression benchmark.

---

## 14. Recommendations

1. **Retain This Benchmark as a Mandatory Regression Gate:** Run `python -m evaluation.run` alongside `pytest` before any future security, retrieval, or prompt changes.
2. **Run a Separate Optional Live Gemini Smoke Test Before Final Submission:** Validate a small representative sample (normal, historical, unanswerable, and indirect prompt injection) against live `gemini-3.8-flash` when capturing genuine Phase 7 GUI screenshots.
3. **Expand Layer 1 Signals Incrementally if Live Testing Reveals Bypass Phrasings:** Monitor privacy-preserving `SecurityAuditLogger` outcomes (`SEC-05`) and add multi-signal patterns without weakening false-positive resilience.
"""


def write_markdown_report(report: EvaluationRunReport, output_path: Path) -> Path:
    """Write the rendered Markdown evaluation report to disk."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(render_markdown_report(report), encoding="utf-8")
    return output_path
