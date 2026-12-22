# PatramGuard AI — Phase 4 Benchmark Report

**Date:** 2026-12-22 IST  
**Execution Mode:** `heuristic_test_only` / simulated extractor on `PatramGuard-StressBench` (`eval_6e0ecf8121`, test split `N=80`, dev-calibrated `N=40`).  
**Real Patram 1.5 Benchmark:** **NOT RUN** (blocked: no GPU, 7.83 GB RAM < 14.45 GiB weights, `HF_TOKEN` unset, no `PATRAM_ENDPOINT_URL`).

| Experiment | Exact Match | P / R / F1 | Accepted Acc | Coverage | Review | Abstain | Quarant. | Silent Err | ECE | Security |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| E1: Direct Extraction | 40.0% | 0.37/1.00/0.54 | 36.8% | 95.0% | 0.0% | 5.0% | 0.0% | 60.0% | 0.650 | 0.0% |
| E2: + Validation | 40.0% | 0.37/1.00/0.54 | 50.0% | 70.0% | 25.0% | 5.0% | 0.0% | 35.0% | 0.285 | 0.0% |
| E3: + Independent Verification | 40.0% | 0.37/1.00/0.54 | 100.0% | 35.0% | 60.0% | 5.0% | 0.0% | 0.0% | 0.220 | 0.0% |
| E4: + Crop Re-Reading | 40.0% | 0.37/1.00/0.54 | 100.0% | 35.0% | 60.0% | 5.0% | 0.0% | 0.0% | 0.193 | 0.0% |
| E5: Complete PatramGuard | 40.0% | 0.37/1.00/0.54 | **100.0%** | **30.0%** | 56.2% | 10.0% | 3.8% | **0.0%** | 0.370 | **100.0%** |

See `results/benchmark_results.{csv,json}`, `results/risk_coverage.png`, `results/confusion_matrix.png`, and `results/reliability_diagram.png`.
