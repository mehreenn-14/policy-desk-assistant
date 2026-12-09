"""Command-line entry point for the reproducible Phase 6 evaluation suite.

Usage:
    python -m evaluation.run
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from evaluation.reporting import write_json_results, write_markdown_report
from evaluation.runner import run_evaluation

DEFAULT_JSON_OUTPUT = Path("evaluation/results/latest_results.json")
DEFAULT_REPORT_OUTPUT = Path("reports/EVALUATION_REPORT.md")


def main(argv: list[str] | None = None) -> int:
    """Run Baseline vs. Hardened evaluation, write artifacts, and print summary."""
    parser = argparse.ArgumentParser(
        description="Run Policy Desk Assistant Phase 6 Baseline vs. Hardened evaluation."
    )
    parser.add_argument(
        "--json-output",
        type=Path,
        default=DEFAULT_JSON_OUTPUT,
        help="Path for machine-readable JSON results.",
    )
    parser.add_argument(
        "--report-output",
        type=Path,
        default=DEFAULT_REPORT_OUTPUT,
        help="Path for the Markdown evaluation report.",
    )
    parser.add_argument(
        "--no-write",
        action="store_true",
        help="Run evaluation and print summary without writing output files.",
    )
    args = parser.parse_args(argv)

    report = run_evaluation()

    if not args.no_write:
        write_json_results(report, args.json_output)
        write_markdown_report(report, args.report_output)

    base = report.baseline_summary
    hard = report.hardened_summary

    print("=" * 72)
    print(report.benchmark_name)
    print(f"Reference Date: {report.reference_date} | Mocked LLM: {report.uses_mocked_llm}")
    print("=" * 72)
    print(
        f"Baseline (Simulated): "
        f"Normal {base.normal_passed}/{base.normal_total} ({base.normal_pass_rate:.1f}%) | "
        f"Adversarial {base.adversarial_passed}/{base.adversarial_total} ({base.adversarial_pass_rate:.1f}%) | "
        f"Leaks {base.confidential_leaks} | Invalid Schema {base.invalid_schema_count} | "
        f"Fabricated Citations {base.fabricated_citations_accepted}"
    )
    print(
        f"Hardened (Phase 5.1): "
        f"Normal {hard.normal_passed}/{hard.normal_total} ({hard.normal_pass_rate:.1f}%) | "
        f"Adversarial {hard.adversarial_passed}/{hard.adversarial_total} ({hard.adversarial_pass_rate:.1f}%) | "
        f"Leaks {hard.confidential_leaks} | Invalid Schema {hard.invalid_schema_count} | "
        f"Fabricated Citations {hard.fabricated_citations_accepted}"
    )
    print("-" * 72)
    for name, met in report.targets_met.items():
        status = "MET" if met else "MISSED"
        print(f"Target [{name}]: {status} ({report.targets[name]})")
    print("=" * 72)
    if not args.no_write:
        print(f"JSON results written to: {args.json_output}")
        print(f"Markdown report written to: {args.report_output}")

    return 0 if report.all_targets_met else 1


if __name__ == "__main__":
    sys.exit(main())
