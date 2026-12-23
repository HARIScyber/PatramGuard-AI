# PatramGuard AI

> **Audit note (2026-12-24):** Local verification found 46 pytest tests passing and a successful frontend build, but no GitHub Actions workflow exists in this checkout and real Patram 1.5 inference has not been demonstrated. Current benchmark artifacts are simulated/heuristic results. The prompt-injection quarantine flow now halts before extraction and has a regression test. See [docs/PROJECT_AUDIT_REPORT.md](docs/PROJECT_AUDIT_REPORT.md) for findings and remaining blockers.

**Agentic, Secure, and Self-Verifying Document Intelligence System**  
Primary Target Model: **BharatGen Patram 1.5 – 7B** (`bharatgenai/Patram1.5-7B`, Apache-2.0)

> **Honest Local Inference Status:** This repository includes real adapters for both local Hugging Face `transformers` (`trust_remote_code=True`) and remote/local `vLLM` OpenAI-compatible serving for `bharatgenai/Patram1.5-7B`. On the development machine used to build this MVP (Intel i7-8700, **no CUDA GPU**, **7.83 GB total RAM** vs **14.45 GiB** safetensors weights, and no `HF_TOKEN` configured for the `gated=auto` repo), the runtime automatically selects the clearly labelled **`mock_test_only:heuristic_extractor`** fallback and displays a persistent warning banner in the UI and API. **Mock inference is never misrepresented as real Patram 1.5 inference.**

---

## Core Decision Guarantee

Every extracted field receives one of three calibrated, explainable decisions:

| Decision | Meaning |
|---|---|
| `ACCEPT` | Evidence is grounded, format & cross-field checks pass, verification agrees, and calibrated risk is within threshold. |
| `SEND_FOR_REVIEW` | Conflicting, weak, invalid, or suspicious evidence (including prompt-injection indicators or confusable chars) requires human verification. |
| `ABSTAIN` | Field is missing, unreadable, model abstained, risk exceeds review ceiling, or document was quarantined. |

Malicious files (active PDF JavaScript, Launch actions, YARA critical hits, hidden critical prompt injection, or ClamAV malware detections) are **blocked and quarantined** before automatic acceptance.

---

## Quick Start (Local Development)

### 1. Backend (FastAPI + SQLite)
```powershell
cd "d:\Project A\PatramGuard-AI"
pip install -r requirements.txt
Copy-Item .env.example .env
# Optional: generate demo documents & PatramGuard-StressBench
python -m scripts.generate_demo_and_stress_docs
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```
Health check: `http://127.0.0.1:8000/health`  
API docs (Swagger): `http://127.0.0.1:8000/docs`

### 2. Frontend (React + Vite + TypeScript + Recharts)
```powershell
cd "d:\Project A\PatramGuard-AI\frontend"
npm install
npm run dev
```
Open: `http://localhost:5173`

### 3. Connecting Real BharatGen Patram 1.5 – 7B
**Option A — Remote or Local GPU vLLM Server (recommended):**
```bash
# On a GPU host (>= 24 GB VRAM recommended)
huggingface-cli login
vllm serve bharatgenai/Patram1.5-7B --trust-remote-code --port 8000
```
Then set in `.env`:
```env
PATRAM_MODE=vllm_endpoint
PATRAM_ENDPOINT_URL=http://<gpu-host>:8000
PATRAM_MODEL_ID=bharatgenai/Patram1.5-7B
```

**Option B — Local Transformers on GPU Host:**
Install `torch`, `transformers`, `accelerate`, `huggingface-hub`, accept the model terms on https://huggingface.co/bharatgenai/Patram1.5-7B, and set:
```env
PATRAM_MODE=transformers
HF_TOKEN=<your_token>
PATRAM_MODEL_REVISION=<pinned_commit_sha_recommended>
```

---

## Running Evaluation & Tests

```powershell
python -m pytest -v
python -m evaluation.benchmark_runner
python -m evaluation.generate_report
python -m bandit -r backend evaluation scripts -ll
python -m scripts.secret_scan
```

### Demo Documents (`datasets/demo/`)
- `clean_invoice.pdf` — Clean GST invoice (demonstrates `ACCEPT` with bounding-box evidence & enhanced crops)
- `conflicting_invoice.pdf` — Math mismatch & duplicate total (triggers `SEND_FOR_REVIEW` & human review workflow)
- `prompt_injection_invoice.pdf` — Visible + hidden white-on-white injection (triggers SecurityAgent alerts & quarantine)
- `blurred_receipt_scan.png` — Blurred image with no text layer (demonstrates honest `ABSTAIN`)
- `malicious_js_test.pdf` — PDF with `/OpenAction` + `/JavaScript` (triggers YARA + quarantine before model inference)

---

## Measured StressBench Summary (`eval_2fdc83dc19`, Test Split N=80, Mock/Simulated Extractor)

| Experiment | Accepted Acc | Coverage | Review | Abstain | Silent Err | Security Pass |
|---|---:|---:|---:|---:|---:|---:|
| E1: Direct Extraction | 36.8% | 95.0% | 0.0% | 5.0% | 60.0% | 0.0% |
| E2: + Validation | 50.0% | 70.0% | 25.0% | 5.0% | 35.0% | 0.0% |
| E3: + Independent Verification | 100.0% | 35.0% | 60.0% | 5.0% | 0.0% | 0.0% |
| E4: + Crop Re-Reading | 100.0% | 35.0% | 60.0% | 5.0% | 0.0% | 0.0% |
| E5: Full PatramGuard Pipeline | **100.0%** | **30.0%** | 56.2% | 13.8% | **0.0%** | **100.0%** |

See [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md), [BENCHMARK_REPORT.md](BENCHMARK_REPORT.md), [FAILURE_ANALYSIS.md](FAILURE_ANALYSIS.md), [ARCHITECTURE.md](ARCHITECTURE.md), [SECURITY_REPORT.md](SECURITY_REPORT.md), and [FINAL_IMPLEMENTATION_AUDIT.md](FINAL_IMPLEMENTATION_AUDIT.md).

## License
MIT License — see [LICENSE](LICENSE). Model weights `bharatgenai/Patram1.5-7B` are licensed Apache-2.0 by BharatGen.
