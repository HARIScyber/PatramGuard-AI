# Deploying Real BharatGen Patram 1.5 – 7B

See the [current deployment assessment](../reports/PRODUCTION_READINESS_REPORT.md) and [inference prerequisites](../reports/PATRAM_REAL_INFERENCE_REPORT.md). The examples below are unvalidated on this host. Keep model services private. The CPU demo setup is in the README. Local smoke verification requires a pinned PATRAM_MODEL_REVISION. Do not treat endpoint configuration as inference evidence.

## Deploy the web workspace

Open [the Render blueprint for this repository](https://render.com/deploy?repo=https://github.com/HARIScyber/PatramGuard-AI) and select the free plan. Render builds the React frontend, installs Tesseract, and runs one FastAPI worker. Once the health check passes, open the HTTPS service URL. The username is `operator`. The patramguard-ai.onrender.com blueprint configures a verifier for its separately issued random password. Other deployments initially use their own generated `ADMIN_API_KEY`. To rotate the workspace login, set `WORKSPACE_PASSWORD` to a fresh secret of at least 32 characters in Render and redeploy. Keep the override set after rotation since removing it restores the configured login. This account can access all workspace documents, reviews, and benchmarks.

The free configuration is for temporary documents. Render's free disk is ephemeral and idle services sleep. For records that must survive restarts, provision durable storage at `/data` with write access for UID 10001 and verify a backup and restore before accepting those records. See [Render's free service limits](https://render.com/docs/free).

The December 25 release audit flags Pillow through 13.0.0 for an ImageMath issue. Recheck the [Pillow advisory](https://osv.dev/vulnerability/GHSA-rr9w-vmjp-9cg9) and rerun the dependency audit when a fixed release becomes available.

Verify the deployment by opening `/health` without credentials, checking that `/api/v1/documents` prompts for credentials, then signing in and processing the bundled sample invoice. Inspect the evidence and open the review queue. The CPU configuration runs heuristic extraction with Tesseract verification. A real Patram backend requires the model configuration below.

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
