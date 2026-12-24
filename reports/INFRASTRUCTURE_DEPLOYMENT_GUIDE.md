# Infrastructure Deployment Guide

## Recommended target

Use an authorized Linux GPU VM or internal GPU endpoint with at least 24 GB VRAM preferred, 32 GB RAM, 30–50 GB storage, CUDA, secure HF login and TLS.

## Standalone service

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r inference_service/requirements-gpu.txt
hf auth login
hf auth whoami
export PATRAM_SERVICE_MODE=local
export PATRAM_SERVICE_MODEL_ID=bharatgenai/Patram1.5-7B
uvicorn inference_service.app:app --host 127.0.0.1 --port 8001
```

Run behind TLS/reverse proxy and store `PATRAM_SERVICE_API_KEY` in a secret manager. Use `deploy/systemd/patram-inference.service` for supervision on Linux.

## Backend remote mode

```text
PATRAM_MODE=vllm_endpoint
PATRAM_ENDPOINT_URL=https://trusted-internal-endpoint
PATRAM_MODEL_ID=bharatgenai/Patram1.5-7B
PATRAM_API_KEY=<secret-manager-value>
OCR_ENGINE=tesseract
REQUIRE_DISTRIBUTED_CONTROLS=true
REDIS_URL=redis://...
```

Do not run `git lfs pull` or a full model download on the current low-memory PC.
