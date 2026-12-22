# PatramGuard AI — Phase 3 Final Audit

**Date:** 2026-12-22 IST  
**Branch:** `phase3/hardening-eval-datasets` (cleanly branched from `main` @ `7172376`)  
**Repository:** `D:\Project A\PatramGuard-AI` (`F:\ChainSight AI` completely untouched)

## Summary of Phase 3 Upgrades
- **Forensic Audit:** `docs/PHASE3_FORENSIC_AUDIT.md`
- **Model Service Resilience:** Separate connect/read timeouts, exponential backoff with jitter (429/500/502/503/504), immediate non-retry on 401/403 & schema errors, `X-Request-ID` correlation IDs, `/v1/models` readiness probe, standardized `verify_real_patram.py` verdict (`REAL_MODEL_VERIFIED` / `BLOCKED` / `FAILED`).
- **Dataset Adapters (`evaluation/datasets/`):** `base_adapter.py` + 7 adapters (`FUNSD`, `SROIE`, `CORD v2`, `DocVQA`, `XFUND`, `IndicDLP`, `Patram-Bench`), SHA-256 deduplication, `datasets/benchmark/README.md`, `docs/DATASET_INTEGRATION_REPORT.md`.
- **Verification Provenance:** Added `verifier_model_id`, `verifier_model_revision`, `ocr_engine`, `evidence_source`, and `correlated_error_limitation` to `VerificationOutcome`.
- **Benchmark Enhancements:** Added per-field breakdown (`per_field_e5`) and `p50_latency_ms` / `p95_latency_ms` to `evaluation/metrics.py` & `benchmark_runner.py`.
- **Testing & Docs:** Added `tests/test_phase3.py` (7 new test groups covering retry/backoff, 401/429/503/schema, dataset adapters/dedup, adversarial verification, path traversal, malformed uploads, unauthorized report download). Created `docs/REAL_PATRAM_INFERENCE_REPORT.md`, `docs/PHASE3_SECURITY_TEST_REPORT.md`, `docs/PHASE3_BENCHMARK_REPORT.md`, `docs/PHASE3_FAILURE_ANALYSIS.md`, `docs/PHASE3_FINAL_AUDIT.md`.

## Honest External Blockers (Unchanged)
1. Real `bharatgenai/Patram1.5-7B` inference: blocked locally (no CUDA GPU, 7.83 GB RAM < 14.45 GiB weights, unset `HF_TOKEN`, no remote `PATRAM_ENDPOINT_URL`).
2. `patrambench/patrambench` & `microsoft/xfund` return HTTP 401 without HF auth; `ai4bharat/indicdlp` is `gated=auto`.
3. `pillow 13.0.0` flagged by `pip-audit` (`CVE-2026-137940`, no patched version published yet).
4. Optional CLIs unavailable locally (`clamscan`, `semgrep`, `gitleaks`, `trivy`, `docker`, `tesseract`).
