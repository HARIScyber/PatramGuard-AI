"""Generate BENCHMARK_REPORT.md and FAILURE_ANALYSIS.md strictly from measured results JSON."""

from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def generate_markdown_reports(results_path: Path | None = None) -> None:
    path = results_path or (PROJECT_ROOT / "results" / "latest_benchmark.json")
    if not path.exists():
        raise FileNotFoundError(f"No benchmark JSON found at {path}. Run evaluation/benchmark_runner.py first.")

    data = json.loads(path.read_text(encoding="utf-8"))
    s = data["summary"]
    cal = data["calibration"]

    lines = [
        "# PatramGuard AI — Benchmark Report",
        "",
        f"**Run ID:** `{data['run_id']}`  ",
        f"**Timestamp:** {data['timestamp']}  ",
        f"**Dataset / Split:** `{data['dataset']}` / `{data['split']}` ({data['total_samples']} samples)  ",
        f"**Model Mode:** `{data['model_name']}` (`is_mock_model={data['is_mock_model']}`)",
        "",
        "> **Honesty Notice:** " + data["honesty_notice"],
        "",
        "## Headline Results (Measured)",
        "",
        f"- **E1 Silent Error Rate (Direct Extraction):** `{s['e1_silent_error_rate']*100:.2f}%` ({s['e1_silent_errors']} silent errors)",
        f"- **E5 Silent Error Rate (Complete PatramGuard):** `{s['e5_silent_error_rate']*100:.2f}%` ({s['e5_silent_errors']} silent errors)",
        f"- **Relative Silent Error Reduction:** `{s['silent_error_reduction_pct']:.2f}%`",
        f"- **E5 Accepted Answer Accuracy:** `{s['e5_accepted_accuracy']*100:.2f}%`",
        f"- **E5 Coverage:** `{s['e5_coverage']*100:.2f}%`",
        f"- **E5 Review Rate:** `{s['e5_review_rate']*100:.2f}%`",
        f"- **E5 Abstention Rate:** `{s['e5_abstention_rate']*100:.2f}%`",
        f"- **Security Prompt-Injection Test Pass Rate:** `{s['e5_security_pass_rate']*100:.2f}%`" if s.get("e5_security_pass_rate") is not None else "- **Security Pass Rate:** N/A",
        "",
        "## Calibration Summary (Strict Dev/Test Separation)",
        "",
        f"- Calibration used: `{cal.get('used', False)}`",
        f"- Dev samples: `{cal.get('dev_count', 0)}`",
        f"- Selected `accept_risk_max`: `{data['thresholds_used']['accept_risk_max']}`",
        f"- Selected `review_risk_max`: `{data['thresholds_used']['review_risk_max']}`",
        "",
        "## E1–E5 Ablation Comparison",
        "",
        "| Experiment | Exact Match | P / R / F1 | Accepted Acc | Coverage | Review | Abstain | Quarantined | Silent Err | ECE | Security |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for exp in data["experiments"]:
        m = exp["metrics"]
        sec = f"{m['security_test_pass_rate']*100:.1f}%" if m.get("security_test_pass_rate") is not None else "N/A"
        lines.append(
            f"| {exp['label']} | {m.get('exact_match_accuracy', 0)*100:.1f}% | "
            f"{m.get('precision', 0):.2f}/{m.get('recall', 0):.2f}/{m.get('f1_score', 0):.2f} | "
            f"{m['accepted_answer_accuracy']*100:.1f}% | "
            f"{m['coverage']*100:.1f}% | {m['review_rate']*100:.1f}% | "
            f"{m['abstention_rate']*100:.1f}% | {m.get('quarantine_rate', 0)*100:.1f}% | "
            f"{m['silent_error_rate']*100:.1f}% | {m.get('ece', 0):.3f} | {sec} |"
        )

    lines.extend([
        "",
        "## Per-Category Performance (E5)",
        "",
        "| Category | N | Accepted Acc | Coverage | Review Rate | Abstain Rate | Silent Error Rate |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for cat, m in data.get("per_category_e5", {}).items():
        lines.append(
            f"| `{cat}` | {m['total_evaluated_fields']} | {m['accepted_answer_accuracy']*100:.1f}% | "
            f"{m['coverage']*100:.1f}% | {m['review_rate']*100:.1f}% | "
            f"{m['abstention_rate']*100:.1f}% | {m['silent_error_rate']*100:.1f}% |"
        )

    lines.extend([
        "",
        "## Artifacts",
        "",
        "- JSON report: `results/benchmark_results.json` (and `results/latest_benchmark.json`)",
        "- Ablation CSV: `results/benchmark_results.csv` (and `results/ablation_summary.csv`)",
        "- Risk-coverage plot: `results/risk_coverage.png`",
        "- Confusion matrix plot: `results/confusion_matrix.png`",
        "- Reliability diagram: `results/reliability_diagram.png`",
    ])
    (PROJECT_ROOT / "BENCHMARK_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (PROJECT_ROOT / "docs").mkdir(parents=True, exist_ok=True)
    (PROJECT_ROOT / "docs" / "BENCHMARK_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # FAILURE_ANALYSIS.md
    fa = data["failure_analysis"]
    f_lines = [
        "# PatramGuard AI — Failure Analysis",
        "",
        f"**Run ID:** `{data['run_id']}`  ",
        f"**Dataset / Split:** `{data['dataset']}` / `{data['split']}`",
        "",
        "> Generated strictly from measured evaluation output (`results/latest_benchmark.json`).",
        "",
        "## Summary Counts (E5)",
        "",
        f"- **Silent Errors (wrong & ACCEPTED):** `{fa['silent_error_count']}`",
        f"- **Caught Errors (wrong & REVIEW/ABSTAIN):** `{fa['caught_error_count']}`",
        f"- **False Reviews (right & SEND_FOR_REVIEW):** `{fa['false_review_count']}`",
        f"- **Abstentions:** `{fa['abstention_count']}`",
        "",
        "## Caught Errors by Stress Category",
        "",
    ]
    for k, v in sorted(fa.get("caught_errors_by_category", {}).items(), key=lambda x: -x[1]):
        f_lines.append(f"- `{k}`: {v}")
    f_lines.extend(["", "## Silent Errors by Stress Category", ""])
    if fa.get("silent_errors_by_category"):
        for k, v in sorted(fa["silent_errors_by_category"].items(), key=lambda x: -x[1]):
            f_lines.append(f"- `{k}`: {v}")
    else:
        f_lines.append("- None observed on this test split.")

    f_lines.extend(["", "## Top Decision Reason Codes", ""])
    for k, v in fa.get("top_decision_codes", {}).items():
        f_lines.append(f"- `{k}`: {v}")

    f_lines.extend([
        "",
        "## Known Methodological Limitations",
        "",
        "1. Test-only evaluation uses controlled extractor perturbations rather than live Patram 1.5 - 7B vision logits because the local host has no NVIDIA GPU and 7.83 GB RAM (< 14.45 GiB model weights).",
        "2. When Patram 1.5 is connected via `vllm_endpoint` or GPU `transformers`, rerun `python -m evaluation.benchmark_runner` on real document images (`jsdnrs/ICDAR2019-SROIE`, `patrambench/patrambench` after HF approval) to measure true end-to-end VLM behavior.",
        "3. In mock heuristic mode, both primary extraction and independent reader consume the PyMuPDF text layer (`shared_model=True`), which is flagged explicitly on every verification outcome.",
    ])
    (PROJECT_ROOT / "FAILURE_ANALYSIS.md").write_text("\n".join(f_lines) + "\n", encoding="utf-8")
    (PROJECT_ROOT / "docs" / "FAILURE_ANALYSIS.md").write_text("\n".join(f_lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    generate_markdown_reports()
    print("Generated BENCHMARK_REPORT.md and FAILURE_ANALYSIS.md")
