# PatramGuard AI — Project Status

**Last Updated:** 2026-12-24 01:52 IST  
**Competition:** PATRAM 1.5 – Track 3: Zero Silent Errors  
**Repository:** https://github.com/HARIScyber/PatramGuard-AI  
**Active Branch:** `phase5/ocr-verification-and-ci` (NOT merged into `main`)

## Independent Audit Update (2026-12-24)

At audit start, commit `9e7f524eea2b324b9c017d6edf465f5222932a8c`, independent local checks found 45 pytest tests passing (two deprecation warnings) and a successful Vite production build (592.56 kB JS chunk warning). The prompt-injection quarantine ordering issue has since been fixed with an early halt and regression test; **46 pytest tests now pass** (two deprecation warnings). No `.github/workflows/` directory was present, so CI is not verified and should not be described as green. Real Patram inference remains blocked on this host. The simulated benchmark remains explicitly distinct from real model evaluation. See [PROJECT_AUDIT_REPORT.md](PROJECT_AUDIT_REPORT.md) and [FINAL_EXECUTION_CHECKLIST.md](FINAL_EXECUTION_CHECKLIST.md).

## Project Maturity
**Hackathon-Ready MVP + Hardened Verification/Security Shell** — ready to plug directly into a live GPU `vllm serve bharatgenai/Patram1.5-7B --trust-remote-code` endpoint.

## Implemented & Verified Features
- FastAPI backend (21 endpoints incl. `/health`, `/api/v1/system/readiness`, `/api/v1/system/status`, upload, extract, verify, evidence, report JSON download, review, security, evaluation).
- React + Vite + TypeScript + Recharts dashboard (7 pages wired to live APIs).
- 7 deterministic coordinated agents (`Orchestrator`, `Understanding`, `Extraction`, `Security`, `Verification`, `Risk`, `Decision`).
- Strict `ExecutionMode` separation (`real_patram_transformers`, `real_patram_vllm`, `mock_test_only`, `heuristic_test_only`) with **zero silent fallback**.
- Resilient vLLM adapter: connect/read timeouts, jittered backoff on HTTP 429/500/502/503/504, immediate non-retry on 401/403 & schema errors, `X-Request-ID`, `/v1/models` readiness probe, `INVALID_IMAGE_INPUT` validation.
- Configurable independent OCR pathway (`OCR_ENGINE=auto|paddleocr|rapidocr_onnxruntime|tesseract|none`) with honest availability & version reporting.
- Security: magic-byte/size/SHA-256 checks, PDF active-content flags, `yara-python` (5 rules), visible + hidden white-text prompt-injection defense, quarantine before model inference, PII masking, `SanitizingLogFilter`, HTTP security headers, API-key enforcement.
- SQLite persistence (7 tables, `PRAGMA foreign_keys=ON`, `journal_mode=WAL`, human review decisions stored separately).
- Evaluation: E1–E5 benchmark runner, `PatramGuard-StressBench` (40 dev / 80 test, strict split separation), Wilson 95% confidence intervals, ECE, confusion matrix, reliability diagram, risk-coverage curve, explicit `result_type` (`SIMULATED_RESULTS` vs `REAL_PATRAM_RESULTS`).
- 7 dataset adapters under `evaluation/datasets/` (`FUNSD`, `SROIE`, `CORD v2`, `DocVQA`, `XFUND`, `IndicDLP`, `Patram-Bench`).

## Real Model Integration Status
- **Verdict:** **`BLOCKED`** (verified via `python -m scripts.verify_real_patram`, exit code `2`).
- **Model:** `bharatgenai/Patram1.5-7B` (`Apache-2.0`, `gated=auto`, live HF API sha `02bef1fe7f`, ~14.45 GiB safetensors).
- **Local Hardware:** Windows 11 Pro · 7.83 GB RAM total · No CUDA GPU · `HF_TOKEN=False` · `PATRAM_ENDPOINT_URL=False` · `torch`/`transformers`/`vllm` not installed.

## Benchmark Result Type
- **Current published results are `SIMULATED_RESULTS`** (`heuristic_test_only` / StressBench, test `N=80`, dev-calibrated `N=40`):
  - E1 Direct: `60.0%` silent error rate, `0.0%` security pass
  - E5 Full PatramGuard: `0.0%` silent error rate, `100.0%` accepted accuracy, `30.0%` coverage, `56.25%` review, `10.0%` abstain, `3.75%` quarantined, `100.0%` security pass, ECE `0.3699`.
- **No third-party datasets have been downloaded or claimed as evaluated.**

## Pending Features / External Blockers
1. Provision a ≥24 GB VRAM NVIDIA GPU host with `HF_TOKEN` accepted on `bharatgenai/Patram1.5-7B`.
2. Start `vllm serve bharatgenai/Patram1.5-7B --trust-remote-code --revision 02bef1fe7f --port 8001` and run `python -m scripts.verify_real_patram` → `REAL_MODEL_VERIFIED`.
3. Install an external OCR engine (`paddleocr`, `rapidocr-onnxruntime`, or `tesseract`).
4. Run real-model E1–E5 on public datasets (`SROIE`, `CORD v2`, `FUNSD`, `DocVQA`, and `Patram-Bench` once HF approved).
5. Monitor upstream PyPI for a patched Pillow release (`pillow 13.0.0` flagged by `pip-audit` for `CVE-2026-137940`, currently the latest version available).
6. Optional CLI tools not installed on this host (reported as **NOT RUN**): `clamscan`, `semgrep`, `gitleaks`, `trivy`, `docker`, `tesseract`, `OWASP ZAP`, `PyRIT`, `Garak`, `Promptfoo`.

## Latest Verified Test Baseline
- **Pytest:** `45 passed` (see final run in `DEVELOPMENT_LOG.md`)
- **Frontend:** `tsc --noEmit` 0 errors, `npm run build` clean
- **Bandit (`-ll`):** 0 issues, 0 warnings
- **Secret scan (`scripts/secret_scan.py`):** 0 potential secrets detected
