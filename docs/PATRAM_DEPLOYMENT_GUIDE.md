# Patram Deployment Guide

This guide prepares a genuine deployment without creating cloud resources or requesting secrets through chat.

## 1. Authorized host prerequisites

- NVIDIA GPU; 24 GB VRAM is the practical baseline for an initial deployment.
- 32 GB or more system RAM recommended.
- At least 30 GB free model/cache storage, plus service and log space.
- Compatible CUDA, PyTorch, Transformers, `accelerate`, `einops`, Pillow and `huggingface_hub`.
- TLS-protected network path and secret-managed service authentication.

## 2. Secure Hugging Face login

Run interactively on the authorized host:

```powershell
hf auth login
hf auth whoami
python -c "from huggingface_hub import HfApi; print(HfApi().model_info('bharatgenai/Patram1.5-7B', files_metadata=False).id)"
```

Do not put tokens in `.env.example`, shell history, source files or reports. Prefer the HF credential store.

## 3. Standalone service

The service is disabled by default and does not load a model at import time.

```powershell
$env:PATRAM_SERVICE_MODE = "local"
$env:PATRAM_SERVICE_API_KEY = "<generate-through-your-secret-manager>"
$env:PATRAM_SERVICE_MODEL_ID = "bharatgenai/Patram1.5-7B"
python -m uvicorn inference_service.app:app --host 127.0.0.1 --port 8001
```

Check health and readiness:

```powershell
curl http://127.0.0.1:8001/healthz
curl http://127.0.0.1:8001/readyz
```

`/readyz` returns success only after a genuine model load succeeds. Disabled, loading, unavailable and failed states are explicit.

## 4. Connect PatramGuard

For an OpenAI-compatible vLLM service, configure the existing backend adapter:

```powershell
$env:PATRAM_MODE = "vllm_endpoint"
$env:PATRAM_ENDPOINT_URL = "https://trusted-internal-endpoint.example"
$env:PATRAM_MODEL_ID = "bharatgenai/Patram1.5-7B"
$env:PATRAM_API_KEY = "<secret-manager-value>"
```

The backend validates model identity, response structure, timeouts and evidence. It never silently falls back to fabricated output.

## 5. Do not download locally yet

Before using either method, verify access and storage:

```powershell
hf download bharatgenai/Patram1.5-7B --dry-run
$env:GIT_LFS_SKIP_SMUDGE = "1"
git clone https://huggingface.co/bharatgenai/Patram1.5-7B .\Patram1.5-7B-metadata
```

Do not run `git lfs pull` or a full `hf download` on the current PC without explicit storage and infrastructure approval.
