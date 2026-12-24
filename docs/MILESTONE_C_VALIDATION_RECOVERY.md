# Milestone C Validation Recovery

**Date:** 2026-12-24  
**Branch:** `phase5/ocr-verification-and-ci`  
**Scope:** Milestone C validation recovery only. Milestones D, E, F and G were not started.

## Authentication check

- `HF_TOKEN` detected in the Codex process: **NO**.
- HF CLI: installed, version `1.30.0`; `hf auth whoami`: **not logged in**.
- Token value was not printed, stored, logged or added to repository files.
- Anonymous Hugging Face metadata request: **not completed**; the environment blocked the socket with `WinError 10013`.
- Authenticated repository access: **UNKNOWN**.
- Gated access acceptance: **UNKNOWN**.
- Model download: **not attempted**.

The previous shell export did not reach this process. In the same PowerShell terminal used to run validation, configure the token without committing it:

```powershell
$env:HF_TOKEN = '<token provided through a secure channel>'
hf auth whoami
python -c "from huggingface_hub import HfApi; print(HfApi().model_info('bharatgenai/Patram1.5-7B', files_metadata=False).id)"
```

Do not place the token in `.env.example`, source code, tests or documentation. Because the token was pasted into chat, rotate it after validation if it was a real long-lived token.

## Environment evidence

- Windows, Python 3.11.7.
- RAM: 7.74 GB total; 0.75 GB available during the recovery check.
- CUDA GPU: unavailable.
- `torch` and `transformers`: installed.
- Estimated model weights: 14.45 GiB.
- Tesseract CLI: not found.
- `pytesseract`, RapidOCR and PaddleOCR: not installed.
- Docker CLI exists, but the daemon is unavailable.
- Hugging Face socket access was blocked by the current environment.
- Git LFS: installed, version `3.6.1`.

## Code changes

- Added `PATRAM_LOCAL_TIMEOUT_SECONDS` configuration.
- Added `backend/model/patram_worker.py` as a terminable local inference worker.
- Refactored `TransformersPatramAdapter` so API callers do not execute model generation in-process.
- Parent process kills timed-out workers, cleans request files, handles worker crashes and preserves structured model states.
- Child workers inherit environment-based authentication without serializing tokens into request files or output.
- Added timeout and crash regression tests.

## Validation boundary

The recovery sprint could not execute real OCR or genuine Patram inference because the OCR runtime, GPU, token and trusted endpoint were unavailable. No model weights were downloaded and no mocked result was reported as genuine.

Classification remains **D — both OCR and Patram inference blocked**.

## Prepared commands

```powershell
hf auth login
hf auth whoami
python -c "from huggingface_hub import HfApi; print(HfApi().model_info('bharatgenai/Patram1.5-7B', files_metadata=False).id)"
python scripts/run_patram_smoke_test.py --image datasets/demo/blurred_receipt_scan.png
```

Run these from an authorized terminal or GPU host. Do not paste credentials into chat or commit them.

## Recovery validation

- `python -m pytest -q`: **87 passed, 1 warning in 31.69s**.
- `python -m compileall -q backend tests`: passed.
- `python -m bandit -r backend -ll`: no issues identified; 5,987 lines scanned.
- `python scripts/secret_scan.py`: clean, 0 potential secrets.
- `git diff --check`: passed with normal Windows line-ending notices.
- Repository token-like pattern scan: no token-like pattern found.
