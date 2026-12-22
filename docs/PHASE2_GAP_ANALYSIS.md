# PatramGuard AI — Phase 2 Gap Analysis

**Inspected:** 2026-12-22 22:07 IST  
**Repository:** `D:\Project A\PatramGuard-AI` (`F:\ChainSight AI` untouched)  
**Baseline Test Run:** `python -m pytest -q` → **20 passed, 3 warnings** (12.08s)

## 1. Current Verified Project State

| Area | Status | Evidence |
|---|---|---|
| FastAPI backend & 19 endpoints | Working | `backend/main.py`, `backend/api/*.py`, 20/20 tests passing |
| React + Vite + TS + Recharts frontend | Working | 7 pages, `tsc --noEmit` 0 errors, `vite build` 3.63s |
| SQLite persistence (7 tables) | Working (needs PRAGMA hardening) | `patramguard.db`, `backend/database/models.py` |
| Document ingestion & OpenCV preprocessing | Working | `backend/processing/*.py` |
| YARA (`yara-python`) + Prompt Protection + PII | Working | `security_rules/patramguard_rules.yar`, `backend/security/*.py` |
| Patram 1.5 adapters | Implemented, **not live-verified** | `backend/model/patram_client.py` |
| Real Patram 1.5 – 7B inference | **Externally Blocked** | No CUDA GPU, 7.83 GB RAM < 14.45 GiB weights, no `HF_TOKEN`, HF raw files return HTTP 401 |
| Git repository | **Not initialized** | `git status` → `fatal: not a git repository` |
| `bandit` / `pip-audit` CLIs | Installed | Both `.exe` present in Python311 Scripts |
| `clamscan`, `semgrep`, `gitleaks`, `trivy`, `docker`, `tesseract` | **Unavailable locally** | Confirmed via `Get-Command` |

## 2. What Is Genuinely Complete vs Mocked vs Externally Blocked

- **Genuinely Complete (real code, real execution):** File validation, SHA-256, PDF structure flags, PyMuPDF rendering/bbox/hidden-text extraction, OpenCV blur/skew/denoise/CLAHE/crop, `yara-python` scanning, prompt-injection detection, PII regex detection & masking, format & cross-field validators, crop spatial clip re-read, risk scoring, dev calibration, SQLite persistence, human review separation, FastAPI API, React dashboard.
- **Mocked / Heuristic / Simulated:**
  - `mock_test_only:heuristic_extractor` extracts real text from PDF text layers using regexes — **NOT** Patram 1.5 vision inference.
  - Existing E1–E5 benchmark (`eval_2fdc83dc19`: 60.0% → 0.0% silent error rate) evaluates the verification/decision pipeline on **synthetic StressBench simulated extractor outputs**, NOT real Patram 1.5 outputs.
- **Externally Blocked:**
  - `bharatgenai/Patram1.5-7B`: `gated=auto`, raw files (`README.md`, `config.json`, `generation_config.json`) return HTTP 401 without `HF_TOKEN`; weights total 15.52 GB (`14.45 GiB`) exceeding local 7.83 GB RAM and requiring CUDA GPU.
  - `patrambench/patrambench`: HTTP 401 Unauthorized without HF token/access approval.
  - Optional CLIs unavailable (`clamscan`, `semgrep`, `gitleaks`, `trivy`, `docker`, `tesseract`).

## 3. Confirmed Bugs, Technical Gaps & Security Weaknesses

| ID | Severity | Finding | Location |
|---|---|---|---|
| **GAP-01** | **HIGH** | Explicit `PATRAM_MODE=transformers` silently falls back to `mock_test_only` when GPU/auth is unavailable — violates no-silent-fallback rule. | `backend/model/model_loader.py` |
| **GAP-02** | **HIGH** | Execution modes are not standardized to `real_patram_transformers` / `real_patram_vllm` / `mock_test_only` / `heuristic_test_only` across API/DB/UI. | `backend/model/`, `backend/schemas/models.py`, `frontend/` |
| **GAP-03** | **HIGH** | SQLite engine does not enable `PRAGMA foreign_keys=ON`, `journal_mode=WAL`, or `busy_timeout=5000` on connection. | `backend/database/models.py` |
| **GAP-04** | **MEDIUM** | Missing HTTP security headers middleware (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Cache-Control`). | `backend/main.py` |
| **GAP-05** | **MEDIUM** | Page & crop preview routes do not enforce `verify_api_key` when `API_KEY` is configured. | `backend/api/document_routes.py` |
| **GAP-06** | **MEDIUM** | Missing `QUARANTINED` as distinct field-level/UI decision display & missing downloadable JSON report endpoint + UI button. | `backend/schemas/models.py`, `backend/api/`, `frontend/` |
| **GAP-07** | **MEDIUM** | Missing strict 3-way split (`dev` / `val` / `test`), exact match, Precision/Recall/F1, ECE calibration error, reliability diagram, confusion matrix, and photocopy/low-contrast/layout/malicious-PDF stress categories. | `evaluation/`, `scripts/generate_demo_and_stress_docs.py` |
| **GAP-08** | **MEDIUM** | Deprecated `import fitz` triggers `FutureWarning`; should use `import pymupdf`. | `backend/processing/pdf_processor.py`, `backend/verification/crop_verifier.py` |
| **GAP-09** | **LOW** | Broad `except Exception:` blocks in `repository.py`, `model_loader.py`, `image_preprocessing.py`, `privacy.py` without debug logging or narrower exception types. | multiple |
| **GAP-10** | **LOW** | Missing `docs/ADVANCED_SECURITY_AUDIT.md`, `docs/PATRAM_GPU_DEPLOYMENT.md`, `docs/TWO_PAGE_TECHNICAL_WRITEUP.md`, `Dockerfile`, and `git init`. | repo root / `docs/` |

## 4. Prioritised Top 5 Implementation Tasks

1. **Task 1 (Phase B):** Enforce strict no-silent-fallback execution modes (`ExecutionMode`: `real_patram_transformers`, `real_patram_vllm`, `mock_test_only`, `heuristic_test_only`), retries/timeouts, structured error responses, and GPU deployment guide (`docs/PATRAM_GPU_DEPLOYMENT.md`).
2. **Task 2 (Phase C–D):** Improve field validation (certificates, application forms, receipts, Indian IDs), add `QUARANTINED` decision separation, upgrade `evaluation/metrics.py` with Exact Match, Precision/Recall/F1, ECE, reliability diagram & confusion matrix.
3. **Task 3 (Phase E & J):** Harden FastAPI security headers, API-key checks, SQLite WAL/FK pragmas, PII-safe logging util, fix `import pymupdf`, run `pip-audit` & `bandit`, and write `docs/ADVANCED_SECURITY_AUDIT.md`.
4. **Task 4 (Phase F–G):** Upgrade StressBench to strict `dev` / `val` / `test` splits with 15 categories and reproducible transform metadata; generate all required artifacts (`results/benchmark_results.{csv,json}`, `risk_coverage.png`, `confusion_matrix.png`, `reliability_diagram.png`, `docs/BENCHMARK_REPORT.md`, `docs/FAILURE_ANALYSIS.md`).
5. **Task 5 (Phase H–I–K–L):** Add downloadable JSON report endpoint + UI button, display `execution_mode` & `QUARANTINED` clearly across UI, expand `pytest` suite (30+ tests covering no-silent-fallback, FK constraints, headers, P/R/F1/ECE, report download), verify `tsc` + `vite build`, initialize clean docs (`docs/TWO_PAGE_TECHNICAL_WRITEUP.md`), and update all audits.

## 5. Exact Files to Modify / Create
- `backend/schemas/models.py`, `backend/model/model_loader.py`, `backend/model/patram_client.py`, `backend/model/mock_model.py`
- `backend/database/models.py`, `backend/database/repository.py`, `backend/main.py`, `backend/api/document_routes.py`, `backend/api/verification_routes.py`, `backend/utils/logging_utils.py`
- `backend/processing/pdf_processor.py`, `backend/verification/crop_verifier.py`, `backend/verification/field_validator.py`, `backend/decision/decision_engine.py`, `backend/agents/decision_agent.py`
- `evaluation/metrics.py`, `evaluation/risk_coverage.py`, `evaluation/benchmark_runner.py`, `evaluation/generate_report.py`, `scripts/generate_demo_and_stress_docs.py`
- `frontend/src/types/api.ts`, `frontend/src/services/api.ts`, `frontend/src/components/StatusBadge.tsx`, `frontend/src/pages/ResultsPage.tsx`, `frontend/src/pages/BenchmarkPage.tsx`, `frontend/src/App.tsx`
- `tests/test_phase2.py`, `docs/*.md`

## 6. Verification Commands
```powershell
python -m pytest -v
python -m evaluation.benchmark_runner
python -m evaluation.generate_report
python -m bandit -r backend evaluation scripts -ll
pip-audit --local
python -m scripts.secret_scan
cd frontend && npx tsc --noEmit && npm run build
```
