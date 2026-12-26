# Deploying Real BharatGen Patram 1.5 – 7B

See the [current deployment assessment](../reports/PRODUCTION_READINESS_REPORT.md) and [inference prerequisites](../reports/PATRAM_REAL_INFERENCE_REPORT.md). The examples below are unvalidated on this host. Keep model services private. The CPU demo setup is in the README. Local smoke verification requires a pinned PATRAM_MODEL_REVISION. Do not treat endpoint configuration as inference evidence.

## Deploy the web workspace

The hosted workspace is for one trusted operator who can access every document, review and benchmark. Use HTTPS and a single instance with one worker. The URL stays the same. The app now shows a password form instead of the browser username prompt.

1. New service: use the [Render blueprint](https://render.com/deploy?repo=https://github.com/HARIScyber/PatramGuard-AI). It generates separate `ADMIN_API_KEY` and `WORKSPACE_PASSWORD` secrets. Existing service: **before releasing**, set both in Render Environment to different random values (use 32 random bytes encoded as hex for each). Remove obsolete `WORKSPACE_LOGIN_HOST` and `WORKSPACE_LOGIN_SHA256` settings. Never use an API key as the login password.
2. Connect the service to GitHub branch `main`, Dockerfile `deploy/Dockerfile`, health path `/ready`. Sync the Blueprint or select **After CI Checks Pass** manually for an existing service. Verify the release commit in Render. GitHub Actions tests on pull requests and pushes; its container test generates disposable credentials. No deploy hook or production secrets are needed in Actions.
3. Open the HTTPS root in a fresh tab. Sign in with **only** `WORKSPACE_PASSWORD` from Render Environment. Sign out under workspace/system details. Server sessions expire after one hour by default (300–28800 seconds via `WORKSPACE_SESSION_SECONDS`), on restart, or when evicted after eight sessions. Failed and successful sign-ins share a per-workspace rate limit. Rotate the password by replacing the variable and restarting the service. Missing or reused secrets prevent startup.

For local development, keep secrets only in an ignored project-root `.env` copied from `.env.example` or inject them at runtime. Never put secrets in `frontend/`, `VITE_*`, images, build arguments, logs or Git. Revoke any credentials shared in chat or previously committed; removing a file is not rotation.

The free configuration is for temporary documents. Render's free disk is ephemeral and idle services sleep. For records that must survive restarts, provision durable storage at `/data` with write access for UID 10001 and verify a backup and restore before accepting those records. See [Render's free service limits](https://render.com/docs/free).

CI and both Docker builds use `requirements-release.txt`, which pins the [upstream Pillow fix](https://github.com/python-pillow/Pillow/commit/f1d7ae17507a9131ee5f7599dd045a6ef4d40e08) by commit and SHA-256. This is a temporary development snapshot, not a stable release. For a manual Linux release build use Python 3.11, build-essential, libjpeg-dev, zlib1g-dev and libfreetype6-dev in a clean environment. Do not deploy from the development or Colab requirements alone.

CI verifies the installed archive digest and codecs. Keep both `python -m pip_audit` and `python -m pip_audit -s osv --strict`: PyPI may skip unpublished versions, and a clean OSV response alone cannot establish that a patch is present. Once a [fixed release](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) is available, raise the minimum Pillow version, replace the source pin and provenance check with a fixed-release requirement, and rerun both audits and the container smoke test.

## Verify a rollout

After Render reports the new deployment live, run **Actions → Verify Render deployment → Run workflow** on main, or run `python -m scripts.check_deployment $(git rev-parse HEAD)` from the intended checkout. This separate, manual check avoids making the deployment wait for its own verification. It checks the public URL without credentials: the password form must load, anonymous API access must return 401 with the session header and no browser prompt, and readiness must report the expected Render commit. An HTTP Basic challenge indicates an older deployment or an upstream authentication layer. Compare Render Events and the deployed SHA to GitHub before changing passwords.

`/health` only checks liveness. `/ready` checks a database query against the document table, a temporary write in uploads, OCR discovery and the scanner executable if required. It returns 503 on failed checks. It does not test real OCR accuracy, model inference, scanner signatures, backups or durable storage. Also sign in over HTTPS, process the synthetic sample invoice, check evidence, sign out and confirm that the workspace is locked again.

## Storage and malware scanning

- SQLite remains the default. For a provisioned PostgreSQL database, set the secret `DATABASE_URL` to the provider connection string with its required TLS options. The app uses psycopg 3 for `postgres://` and `postgresql://` URLs. Use a dedicated role and database. Switching URLs does not transfer existing records. Back up and migrate existing data separately before cutover.
- PostgreSQL stores records, **not uploaded files**. Preserve the matching storage directory. CI exercises a disposable PostgreSQL 16 database, then dumps and restores the synthetic database and checks documents and fields. This is not a backup of your service. Before real use, pause writes, snapshot the database and files together, restore both in an isolated environment, and verify the document, previews and evidence. Rehearse rollback before switching production traffic.
- For mandatory malware checks, provision ClamAV and current signatures first, set `ENABLE_CLAMAV=true` and `REQUIRE_CLAMAV=true`, and test both clean and scanner-unavailable scenarios. A failed required scan rejects uploads before parsing and blocks processing. The bundled demo image does not include a scanner or signature updater. Enabling mandatory scanning there will make it unready.

The CPU configuration runs heuristic extraction with Tesseract verification. A real Patram backend requires the model configuration below.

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
