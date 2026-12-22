# PatramGuard AI — Phase 4 Forensic Audit

**Date:** 2026-12-22 IST  
**Branch:** `phase3/hardening-eval-datasets` (NOT merged into `main`)  
**Previous Commit:** `5e2918b` (`Phase 3: model resilience, dataset adapters, provenance, adversarial tests & audits`)

## Verified Environment & Package Versions
- **OS / RAM / GPU:** Windows 11 Pro · **7.83 GB RAM total / 0.93 GB free** · **No CUDA GPU** (`nvidia-smi` not found)
- **Python:** `3.11.9`
- **Installed Core:** `fastapi 0.111.0`, `uvicorn 0.30.1`, `pydantic 2.14.1`, `sqlalchemy 2.0.31`, `pymupdf 2.3`, `opencv-python-headless 5.1.0.95`, `pillow 13.0.0`, `numpy 2.4.6`, `pandas 3.1.1`, `scikit-learn 1.9.1`, `yara-python 4.5.4`, `httpx 0.27.0`, `pytest 9.1.1`, `bandit 1.9.4`, `pip-audit 2.10.1`
- **Not Installed Locally:** `torch`, `transformers`, `accelerate`, `vllm`, `presidio-analyzer`
- **Auth Flags (boolean only):** `HF_TOKEN=False`, `HUGGING_FACE_HUB_TOKEN=False`, `PATRAM_ENDPOINT_URL=False`, HF cache token=`False`

## Live HF Access Probe
- `HTTP 200` — `https://huggingface.co/api/models/bharatgenai/Patram1.5-7B` (public metadata only; `gated=auto`, `apache-2.0`)
- `HTTP 401 Unauthorized` — `.../raw/main/README.md`
- `HTTP 401 Unauthorized` — `.../raw/main/config.json`

## Phase 4 Code Changes
1. Added `GET /api/v1/system/readiness` (`backend/main.py`) separated from `/health`, returning `verdict` (`READY` / `BLOCKED` / `ENDPOINT_NOT_READY`) and live vLLM probe output.
2. Added strict non-empty image validation (`INVALID_IMAGE_INPUT`) in `VLLMEndpointAdapter.extract()` (`backend/model/patram_client.py`).
3. Added `tests/test_phase4.py` covering readiness reporting, missing-image validation, and verification provenance fields.
