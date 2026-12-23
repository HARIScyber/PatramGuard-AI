# PatramGuard AI — Phase 5 Audit & Engineering Report

**Date:** 2026-12-24 01:25 IST  
**Branch:** `phase5/ocr-verification-and-ci` (branched cleanly from `phase3/hardening-eval-datasets` @ `0931145`; NOT merged into `main`)  
**Repository:** `D:\Project A\PatramGuard-AI` (`F:\ChainSight AI` untouched)

## 1. Repository Audit Summary (Before Edits)
- **A. Existing Architecture:** 15-layer FastAPI + SQLite (WAL, FK) + 7 deterministic agents + React/Vite/TS/Recharts (7 pages).
- **B. Working Features:** 21 API endpoints (incl. `/health`, `/api/v1/system/readiness`, `/api/v1/system/status`, `/report` JSON download), file/PDF/YARA/prompt/PII security, OpenCV preprocessing, verification provenance, risk scoring & dev calibration, E1–E5 benchmark runner, 39 passing tests.
- **C. Missing Features Identified:** No optional external OCR engine adapter (`paddleocr`/`rapidocr`/`tesseract`), no Wilson 95% confidence intervals on benchmark metrics, no explicit `result_type` (`SIMULATED_RESULTS` vs `REAL_PATRAM_RESULTS`) tag in benchmark JSON, no unit tests covering all 7 correlated/disagreement verification cases explicitly.
- **D. Hardware & Model Access Recheck:** Windows 11 Pro · **7.83 GB RAM total / 2.34 GB free** · **No CUDA GPU** · `HF_TOKEN=False` · `PATRAM_ENDPOINT_URL=False` · `torch`/`transformers`/`vllm` not installed.
- **E. Pillow Advisory Recheck:** `pip index versions pillow` confirms `13.0.0` is the **latest** published release on PyPI (no upstream patch yet for `CVE-2026-137940`).

## 2. Changes Implemented (Phase 5–8 Safe Local Upgrades)
- Created `backend/verification/ocr_reader.py`: optional independent OCR pathway supporting `paddleocr`, `rapidocr_onnxruntime`, and `pytesseract`+`tesseract`, reporting honest unavailability and engine/version metadata.
- Updated `backend/agents/verification_agent.py`: records real `ocr_engine` label (`<engine>:<version>` or `pymupdf_native_text (no external OCR installed)`).
- Updated `evaluation/metrics.py`: added `wilson_ci_95()` and 95% CIs for `accepted_answer_accuracy_ci95`, `exact_match_accuracy_ci95`, `coverage_ci95`, and `silent_error_rate_ci95`.
- Updated `evaluation/benchmark_runner.py`: added explicit `"result_type": "SIMULATED_RESULTS"`.
- Added `tests/test_phase5.py`: OCR unavailability/missing-image tests, all 7 verification scenarios (incl. correlated error caught by cross-field math!), and Wilson CI tests.

## 3. Verification Results (Measured)
- **Pytest:** **`43 passed, 2 warnings` in `11.90s`**
- **Bandit (`-ll`):** 0 issues, 0 warnings
- **Secret Scan:** `SECRET SCAN CLEAN: 0 potential secrets detected.`
- **Real Patram Check (`scripts/verify_real_patram.py`):** **`STATUS: BLOCKED`** (exit code `2`)
- **Benchmark (`SIMULATED_RESULTS`, test N=80, dev-calibrated N=40):** E1 `60.0%` silent error rate → E5 `0.0%` silent error rate, `100.0%` accepted accuracy, `30.0%` coverage, `100.0%` security pass, ECE `0.3699`.

## 4. Next Unblocking Step
Provision a ≥24 GB VRAM GPU host with `HF_TOKEN`, run `vllm serve bharatgenai/Patram1.5-7B --trust-remote-code --revision 02bef1fe7f`, set `PATRAM_MODE=vllm_endpoint` + `PATRAM_ENDPOINT_URL`, run `python -m scripts.verify_real_patram` to reach `REAL_MODEL_VERIFIED`, install an external OCR engine (`paddleocr` or `rapidocr-onnxruntime` or `tesseract`), and execute real-model E1–E5 on public datasets (`SROIE`, `CORD v2`, `FUNSD`, `DocVQA`, and `Patram-Bench` once approved).
