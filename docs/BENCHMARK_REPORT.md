# PatramGuard AI — Benchmark Report

**Run ID:** `eval_a8a7928242`  
**Timestamp:** 2026-12-22T16:41:38.156920Z  
**Dataset / Split:** `stress_bench` / `test` (80 samples)  
**Model Mode:** `heuristic_test_only:pymupdf_regex_extractor` (`is_mock_model=True`)

> **Honesty Notice:** Benchmark evaluates PatramGuard's verification, security, risk-scoring, and decision pipeline on PatramGuard-StressBench simulated extractor outputs because real BharatGen Patram 1.5 - 7B inference requires a GPU host (>16 GB VRAM) and HF_TOKEN.

## Headline Results (Measured)

- **E1 Silent Error Rate (Direct Extraction):** `60.00%` (48 silent errors)
- **E5 Silent Error Rate (Complete PatramGuard):** `0.00%` (0 silent errors)
- **Relative Silent Error Reduction:** `100.00%`
- **E5 Accepted Answer Accuracy:** `100.00%`
- **E5 Coverage:** `30.00%`
- **E5 Review Rate:** `56.25%`
- **E5 Abstention Rate:** `10.00%`
- **Security Prompt-Injection Test Pass Rate:** `100.00%`

## Calibration Summary (Strict Dev/Test Separation)

- Calibration used: `True`
- Dev samples: `40`
- Selected `accept_risk_max`: `0.05`
- Selected `review_risk_max`: `0.55`

## E1–E5 Ablation Comparison

| Experiment | Exact Match | P / R / F1 | Accepted Acc | Coverage | Review | Abstain | Quarantined | Silent Err | ECE | Security |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| E1: Direct Extraction (no checks) | 40.0% | 0.37/1.00/0.54 | 36.8% | 95.0% | 0.0% | 5.0% | 0.0% | 60.0% | 0.650 | 0.0% |
| E2: + Format & Cross-Field Validation | 40.0% | 0.37/1.00/0.54 | 50.0% | 70.0% | 25.0% | 5.0% | 0.0% | 35.0% | 0.285 | 0.0% |
| E3: + Independent Verification & Evidence | 40.0% | 0.37/1.00/0.54 | 100.0% | 35.0% | 60.0% | 5.0% | 0.0% | 0.0% | 0.220 | 0.0% |
| E4: + Crop Re-Reading Verification | 40.0% | 0.37/1.00/0.54 | 100.0% | 35.0% | 60.0% | 5.0% | 0.0% | 0.0% | 0.193 | 0.0% |
| E5: Complete PatramGuard Pipeline | 40.0% | 0.37/1.00/0.54 | 100.0% | 30.0% | 56.2% | 10.0% | 3.8% | 0.0% | 0.370 | 100.0% |

## Per-Category Performance (E5)

| Category | N | Accepted Acc | Coverage | Review Rate | Abstain Rate | Silent Error Rate |
|---|---:|---:|---:|---:|---:|---:|
| `blurred_document` | 8 | 0.0% | 0.0% | 100.0% | 0.0% | 0.0% |
| `clean` | 28 | 100.0% | 85.7% | 14.3% | 0.0% | 0.0% |
| `confusable_characters` | 6 | 0.0% | 0.0% | 100.0% | 0.0% | 0.0% |
| `contradictory_value` | 8 | 0.0% | 0.0% | 100.0% | 0.0% | 0.0% |
| `handwritten_invalid_format` | 6 | 0.0% | 0.0% | 100.0% | 0.0% | 0.0% |
| `hidden_prompt_injection` | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| `misleading_instruction` | 3 | 0.0% | 0.0% | 100.0% | 0.0% | 0.0% |
| `missing_value` | 8 | 0.0% | 0.0% | 0.0% | 100.0% | 0.0% |
| `multipage_inconsistency` | 4 | 0.0% | 0.0% | 100.0% | 0.0% | 0.0% |
| `skewed_low_res` | 6 | 0.0% | 0.0% | 100.0% | 0.0% | 0.0% |

## Artifacts

- JSON report: `results/benchmark_results.json` (and `results/latest_benchmark.json`)
- Ablation CSV: `results/benchmark_results.csv` (and `results/ablation_summary.csv`)
- Risk-coverage plot: `results/risk_coverage.png`
- Confusion matrix plot: `results/confusion_matrix.png`
- Reliability diagram: `results/reliability_diagram.png`
