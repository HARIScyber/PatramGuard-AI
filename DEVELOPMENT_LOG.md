# PatramGuard AI — Live Development Log

**Project:** PatramGuard AI – Agentic, Secure and Self-Verifying Document Intelligence System  
**Primary Target Model:** `bharatgenai/Patram1.5-7B` (Apache-2.0, `gated=auto`, ~14.45 GiB safetensors)  
**Repository Root:** `d:\Project A\PatramGuard-AI`  
**Started:** 2026-12-22 21:34 IST

---

## Phase 1: Workspace, Hardware & Model Access Inspection (2026-12-22 21:34 IST)

### Findings (Measured Directly)
- **Existing Workspace:**
  - `f:\ChainSight AI` contains an unrelated existing project — **preserved untouched**.
  - `d:\Project A` was empty (296.1 GB free) — selected as root for `PatramGuard-AI/`.
- **Hardware:**
  - OS: Microsoft Windows 11 Pro 10.0.26300
  - CPU: Intel(R) Core(TM) i7-8700 CPU @ 3.20GHz (6 cores / 12 logical processors)
  - RAM: **7.83 GB total** (~0.73 GB free at inspection time)
  - GPU: **None** (`nvidia-smi` not found)
  - Disk Free: C: 53.4 GB, D: 296.1 GB, F: 439.4 GB
- **Runtimes & Security Tools:**
  - Python 3.11.9, Node v24.22.1, npm 11.19.1, Git 2.56.0
  - Pre-installed Python libs: FastAPI 0.111, Uvicorn 0.30.1, Pydantic 2.14.1, SQLAlchemy 2.0.31, NumPy 2.4.6, OpenCV headless 5.1.0, Pillow 13.0, Pandas 3.1.1, pytest 9.1.1, httpx 0.27.0
  - Missing CLI tools: `docker`, `clamscan` (ClamAV), `yara`, `gitleaks`, `tesseract`, `huggingface-cli`/`hf`
- **Hugging Face & Model Access Check (Live API):**
  - `HF_TOKEN` / `HUGGING_FACE_HUB_TOKEN`: **Not set**, no cached token.
  - `bharatgenai/Patram1.5-7B`: `gated=auto`, `private=False`, `license=apache-2.0`, `pipeline=image-text-to-text`.
    - Weight shards: `model-00001-of-00003.safetensors` (5.35 GB), `model-00002-of-00003.safetensors` (5.36 GB), `model-00003-of-00003.safetensors` (4.81 GB). **Total: 15.52 GB (14.45 GiB)**.
    - Custom remote code: `configuration_patram15.py`, `modeling_patram15.py`, `image_processing_patram15.py`, `chat_template.jinja`, `vllm_patch/`.
  - **Honest Inference Blocker:** Local Patram 1.5 - 7B inference cannot run on this machine due to: (1) no NVIDIA GPU, (2) 7.83 GB total RAM < 16–24 GB required for 14.45 GiB bf16 weights, and (3) missing `HF_TOKEN` for `gated=auto` repository.
  - **Architecture Decision:** Implement the real `transformers` (`trust_remote_code=True`) AND remote `vllm_endpoint` adapters inside `backend/model/`, plus an explicitly labelled `mock_test_only` / local heuristic fallback mode that **never** masquerades as real Patram 1.5 inference.
- **Dataset Access Check (Live HF API):**
  - `patrambench/patrambench`: HTTP 401 Unauthorized (requires HF authentication / access approval).
  - `jsdnrs/ICDAR2019-SROIE`: Public, `gated=False`, `license=cc-by-4.0`.
  - `pixparse/docvqa-wds`: Public, `gated=False`, `license=mit`.
  - `naver-clova-ix/cord-v2`: Public, `gated=False`, `license=cc-by-4.0`.
  - `nielsr/funsd`: Public, `gated=False`, `license=None` (check original FUNSD site license before redistribution).
  - `ai4bharat/indicdlp`: `gated=auto`, `license=mit`.

## Phase 2: Repository Scaffold & Dependency Setup
- Created modular directory tree in `d:\Project A\PatramGuard-AI`.
- Created `.gitignore`, `.env.example`, `LICENSE`, `requirements.txt`.


## Phase 3–8: Full Implementation, Verification & Bug Fix Log (2026-12-22 21:37–21:48 IST)
- Installed lightweight Python packages cleanly (`pymupdf`, `python-dotenv`, `scikit-learn`, `matplotlib`, `yara-python`, `bandit`, `pip-audit`).
- Implemented Layers 1–15 across `backend/`, `security_rules/`, `evaluation/`, `scripts/`, and `frontend/`.
- Generated 5 demo documents (`datasets/demo/`) and `PatramGuard-StressBench` (40 dev / 80 test samples, strict split separation).
- **Bug Caught & Fixed During Real Execution:** Initial `benchmark_runner.py` run returned `e5_abstention_rate=1.0` due to `"" in s` typo in `backend/verification/field_validator.py:is_unreadable`. Fixed to `"\ufffd" in s` (Unicode replacement character) and re-ran benchmark (`eval_2fdc83dc19`):
  - E1 Direct: 36.8% accepted acc, 95.0% coverage, 60.0% silent error rate (48 silent errors), 0% security pass
  - E5 PatramGuard: 100.0% accepted acc, 30.0% coverage, 56.25% review rate, 13.75% abstain rate, 0.0% silent error rate (0 silent errors), 100.0% security pass
- Fixed Bandit `B310` in `scripts/download_datasets.py` (explicit HTTPS host check) and added configurable `PATRAM_MODEL_REVISION` to mitigate `B615` in `backend/model/patram_client.py`.
- Fixed synthetic test token literal in `tests/test_core_logic.py` so `scripts/secret_scan.py` reports **0 findings**.
- Built React + Vite + TypeScript + Recharts dashboard (`npm install`, `tsc --noEmit` 0 errors, `npm run build` clean in 3.63s).
- Passed all **20/20** automated `pytest` tests.
- Produced all 20 required deliverables including `README.md`, `ARCHITECTURE.md`, `SECURITY_REPORT.md`, `BENCHMARK_REPORT.md`, `FAILURE_ANALYSIS.md`, `FINAL_DEMO_SCRIPT.md`, and `FINAL_IMPLEMENTATION_AUDIT.md`.


## Phase 2: Gap Analysis, No-Silent-Fallback, Security Hardening & Extended Metrics (2026-12-22 22:06–22:14 IST)
- Produced `docs/PHASE2_GAP_ANALYSIS.md` after full repo inspection, git check (not yet initialized), live HF raw-file auth check (HTTP 401), and `pip-audit`.
- Enforced strict `ExecutionMode` (`real_patram_transformers`, `real_patram_vllm`, `mock_test_only`, `heuristic_test_only`) with **no silent fallback** from explicit real modes (`ModelAdapterError`, HTTP 503).
- Added distinct `QUARANTINED` decision status (separate from `ABSTAIN`) and Indian document fields (`ifsc_code`, `receipt_number`, `certificate_number`, `application_id`).
- Migrated deprecated `import fitz` → `import pymupdf` in `pdf_processor.py` & `crop_verifier.py`.
- Hardened SQLite (`PRAGMA foreign_keys=ON`, `journal_mode=WAL`, `busy_timeout=5000`, additive `execution_mode` migration).
- Added FastAPI security headers middleware, `verify_api_key` on page/crop/report routes, downloadable JSON report endpoint (`GET /api/v1/documents/{id}/report`), and global `SanitizingLogFilter`.
- Upgraded evaluation with Exact Match, Precision/Recall/F1, ECE, confusion matrix plot, and reliability diagram (`eval_a8a7928242`).
- Ran `pip-audit` — documented real finding `pillow 13.0.0 (CVE-2026-137940)` in `docs/ADVANCED_SECURITY_AUDIT.md`.
- Updated React frontend with `QUARANTINED` filter/badge, `execution_mode` banner, JSON report download button, and extended benchmark columns.
- Added `docs/PATRAM_GPU_DEPLOYMENT.md`, `scripts/verify_real_patram.py`, `docs/TWO_PAGE_TECHNICAL_WRITEUP.md`, `Dockerfile`, and `tests/test_phase2.py`.


## Phase 5: Independent OCR Pathway, Wilson 95% CIs & Result-Type Separation (2026-12-24 01:25 IST)
- Branched `phase5/ocr-verification-and-ci` from `phase3/hardening-eval-datasets` (`0931145`).
- Rechecked hardware/env: 7.83 GB RAM (2.34 GB free), no CUDA GPU, `HF_TOKEN=False`, `PATRAM_ENDPOINT_URL=False`. `pillow 13.0.0` confirmed latest on PyPI.
- Added `backend/verification/ocr_reader.py` (`paddleocr` / `rapidocr_onnxruntime` / `pytesseract` graceful adapter) and wired real `ocr_engine` status into `VerificationAgent`.
- Added `wilson_ci_95` intervals to `evaluation/metrics.py` and `"result_type": "SIMULATED_RESULTS"` to `evaluation/benchmark_runner.py`.
- Added `tests/test_phase5.py` (all 7 verification scenarios + OCR + Wilson CIs). Total pytest: **43/43 passed**.
- Bandit (`-ll`): 0 issues. Secret scan: 0 findings. `verify_real_patram`: `STATUS: BLOCKED` (honest).

## Phase 6: Repository Discovery and Security Hardening (2026-12-24)

- Re-inspected branch `phase5/ocr-verification-and-ci` at SHA `b48bc985fdcd13d6752f7286f55dfaf8e2219999`; working tree was clean before changes.
- Added `docs/PHASE0_REPOSITORY_DISCOVERY.md` with the current architecture, confirmed gaps, and external blockers.
- Added bounded chunked upload reads with incremental SHA-256 hashing, MIME checks, and configurable PDF/image resource limits.
- Made production authentication fail closed and added separate user, reviewer, and administrator key policies. Protected review listing, evaluation, dashboard, prompt testing, security events, and deletion routes.
- Added `.github/workflows/ci.yml` for backend tests/security checks and frontend type-check/build. No remote GitHub Actions run has been verified.
- Added dependency-security documentation without claiming unavailable `bandit`/`pip-audit` results.
- Focused security/quarantine tests: **16 passed**. Full pytest suite: **53 passed**, one existing FastAPI/httpx deprecation warning.


## Finalization Pass: Configurable OCR, PROJECT_STATUS & Push (2026-12-24 01:52 IST)
- Added `OCR_ENGINE` configuration (`auto | paddleocr | rapidocr_onnxruntime | tesseract | none`) in `backend/config.py`, `.env.example`, `backend/verification/ocr_reader.py`, `backend/agents/verification_agent.py`, and exposed it in `GET /api/v1/system/status`.
- Added `docs/PROJECT_STATUS.md`, `docs/architecture.md`, `docs/security_report.md`, and `docs/deployment_guide.md`.
- Added 2 new tests in `tests/test_phase5.py` (`test_ocr_engine_config_none_and_missing`, `test_system_status_exposes_ocr_and_version`).
- Verification: **45/45 pytest passed** (baseline was 43), Bandit (`-ll`): 0 issues, secret scan: 0 findings, `verify_real_patram`: `STATUS: BLOCKED`.


## Independent Project Audit (2026-12-24)
- Rechecked branch `phase5/ocr-verification-and-ci`, commit `9e7f524eea2b324b9c017d6edf465f5222932a8c`, `origin` remote, and clean working tree at audit start.
- Ran `python -m pytest -q`: **45 passed**, two dependency deprecation warnings. Ran `npm.cmd run build`: passed, with a 592.56 kB minified JS chunk warning.
- Found no `.github/workflows/` directory; GitHub CI status is not verified and this checkout has no CI pipeline definition.
- Confirmed runtime packages for torch/transformers/vLLM and external OCR were unavailable; no CUDA utility found. No real Patram inference was performed.
- Reviewed current official Patram model card and Pillow advisory; current adapter compatibility remains a GPU/endpoint validation task. Pillow 13.0.0 is below the advisory's fixed 13.1.0 version and should be updated.
- Identified a critical pipeline issue: prompt-injection quarantine after text scanning does not halt extraction. Also upload size enforcement occurs after reading the full request body.
- Added detailed audit, model, CI/CD, security, performance, roadmap and execution checklist documents under `docs/`. At this point no commit or push had been made.
- Before publishing the audit, fixed the post-understanding prompt-injection quarantine path to halt before extraction and added `test_prompt_injection_quarantine_stops_before_extraction`; final pytest result: **46 passed**, two deprecation warnings.
