# Deploying Real BharatGen Patram 1.5 – 7B

See the [current deployment assessment](../reports/PRODUCTION_READINESS_REPORT.md) and [inference prerequisites](../reports/PATRAM_REAL_INFERENCE_REPORT.md). The examples below are unvalidated on this host. Keep model services private. The CPU demo setup is in the README. Local smoke verification requires a pinned PATRAM_MODEL_REVISION. Do not treat endpoint configuration as inference evidence.

## Why Local Inference Cannot Run on the Dev Laptop
- **Model:** `bharatgenai/Patram1.5-7B` (`Apache-2.0`, `gated=auto`)
- **Verified safetensors size:** `15,521,719,860` bytes (**14.46 GiB**) across 3 shards
- **Local host:** Intel i7-8700, **no CUDA GPU**, **7.83 GB total RAM**
- **Hugging Face access:** Raw files (`README.md`, `config.json`, `generation_config.json`) return **HTTP 401 Unauthorized** without `HF_TOKEN` and model-card acceptance.

## Recommended Deployment (GPU Host + vLLM)
Minimum GPU: **24 GB VRAM** (e.g., A10G, RTX 3090/4090, L4, A100).

1. Accept the model license on https://huggingface.co/bharatgenai/Patram1.5-7B
2. On the GPU host:
```bash
pip install vllm huggingface-hub
huggingface-cli login
vllm serve bharatgenai/Patram1.5-7B \
  --trust-remote-code \
  --revision <VERIFIED_COMMIT_SHA> \
  --host 0.0.0.0 \
  --port 8001
```
3. On the PatramGuard AI backend, configure `.env`:
```env
PATRAM_MODE=vllm_endpoint
PATRAM_ENDPOINT_URL=http://<GPU_HOST>:8001
PATRAM_MODEL_ID=bharatgenai/Patram1.5-7B
PATRAM_MODEL_REVISION=<VERIFIED_COMMIT_SHA>
PATRAM_TIMEOUT_SECONDS=60
```
4. Verify real inference end to end (writes outputs under `results/real_patram_inference/`):
```bash
python -m scripts.verify_real_patram
```

## Alternative: Local Transformers (GPU Host Only)
```bash
pip install torch torchvision transformers accelerate huggingface-hub
```
Set in `.env`:
```env
PATRAM_MODE=transformers
HF_TOKEN=<your_token>
PATRAM_MODEL_REVISION=<VERIFIED_COMMIT_SHA>
```
If `PATRAM_MODE=transformers` or `vllm_endpoint` is explicitly set and requirements fail, PatramGuard raises a structured `ModelAdapterError` — it **never** silently falls back to mock or heuristic inference.
