# Real Patram 1.5 – 7B Inference Verification Report (Phase 3)

**Date:** 2026-12-22 IST  
**Model:** `bharatgenai/Patram1.5-7B` (`Apache-2.0`, `gated=auto`, live HF API rev `02bef1fe7f`)  
**Verification Verdict:** **`BLOCKED`** (honest — never fabricated)

## Exact Live Environment Findings
- **CUDA GPU:** None (`nvidia-smi` not found)
- **System RAM:** `7.83 GB` total (`0.77 GB` free at Phase 3 audit) vs `14.45 GiB` safetensors weights
- **HF Authentication:** `HF_TOKEN` not set; raw files (`README.md`, `config.json`, `generation_config.json`) return HTTP 401
- **Remote Endpoint:** `PATRAM_ENDPOINT_URL` not configured
- **Python ML deps:** `torch` and `transformers` not installed locally

## Phase 3 Adapter Readiness (Implemented & Unit-Tested)
- `backend/model/patram_client.py` supports:
  - `real_patram_transformers` (revision-pinned, `trust_remote_code=True`)
  - `real_patram_vllm` (OpenAI-compatible multimodal endpoint with separate connect/read timeouts, `X-Request-ID` correlation IDs, jittered exponential backoff on HTTP 429/500/502/503/504, immediate non-retry on 401/403, invalid schema error handling, and `/v1/models` readiness probe)
  - `mock_test_only` and `heuristic_test_only` explicitly separated — **zero silent fallback**
- Verified via `tests/test_phase3.py` (503 retry exhaustion, 429 recovery, 401 non-retry, invalid JSON schema) and `scripts/verify_real_patram.py` (returns standardized `STATUS: BLOCKED`, exit code `2`).

## How to Verify Real Inference on a GPU Host
```bash
vllm serve bharatgenai/Patram1.5-7B --trust-remote-code --revision 02bef1fe7f --port 8001
# Set in .env: PATRAM_MODE=vllm_endpoint, PATRAM_ENDPOINT_URL=http://<gpu-host>:8001
python -m scripts.verify_real_patram
```
Only after real responses are saved under `results/real_patram_inference/` will the script print `STATUS: REAL_MODEL_VERIFIED`.
