# Remote GPU Deployment Guide

## Target architecture

```text
PatramGuard backend
  -> HTTPS authenticated request
  -> supervised GPU inference service
  -> official Patram runtime / patched vLLM path
  -> Patram1.5-7B
  -> strict structured response validation
  -> independent OCR/evidence grounding
  -> safe decision or review
```

## Minimum target

- Linux host with NVIDIA driver and CUDA support.
- 24 GB VRAM preferred; 32 GB system RAM preferred.
- 30–50 GB free disk for model, cache and logs.
- Outbound access to Hugging Face or a preapproved model mirror.
- TLS termination, API authentication, request limits and supervised restart.
- Live Redis when distributed rate limiting/admission is required.

## Model deployment

The official model card provides both a vLLM route and a model-specific `vllm_patch/launch_vllm.sh` route. Prefer the official patched route until an unpatched vLLM version is proven against the exact Patram revision and image input path.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r inference_service/requirements-gpu.txt
hf auth login
hf auth whoami
hf download bharatgenai/Patram1.5-7B --local-dir ./Patram1.5-7B --token "$HF_TOKEN"
bash ./Patram1.5-7B/vllm_patch/launch_vllm.sh 0 8000 ./Patram1.5-7B
```

Do not put the token in shell history, Git, reports or service unit files. Use a secret manager or protected environment file.

## Backend integration

Configure the backend only after the endpoint reports the expected model identity:

```text
PATRAM_MODE=vllm_endpoint
PATRAM_ENDPOINT_URL=https://trusted-internal-endpoint
PATRAM_MODEL_ID=bharatgenai/Patram1.5-7B
PATRAM_MODEL_REVISION=<verified-commit-sha>
PATRAM_API_KEY=<secret-manager-value>
OCR_ENGINE=tesseract
REQUIRE_DISTRIBUTED_CONTROLS=true
REDIS_URL=redis://<internal-host>:6379/0
```

The service must fail closed when model identity, authentication, readiness or structured response validation fails. It must never silently replace real inference with heuristics.

## Acceptance checks

1. `/v1/models` reports the expected model ID and verified revision.
2. Health and readiness distinguish process-up from model-loaded.
3. A real image request returns a validated Patram response.
4. Independent OCR/evidence agrees or the result is forced to review.
5. Timeout, crash, overload and malformed response tests pass.
6. GPU memory, latency, throughput and concurrency measurements are recorded.

No paid GPU was provisioned by this sprint.
