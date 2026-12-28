# PatramGuard AI

[![CI](https://github.com/HARIScyber/PatramGuard-AI/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/HARIScyber/PatramGuard-AI/actions/workflows/ci.yml)
 · [Deployment guide](docs/deployment_guide.md) · [Release checklist](reports/PRODUCTION_READINESS_REPORT.md) · [CPU benchmark](reports/REAL_BENCHMARK_REPORT.md)

PatramGuard AI is a document review workspace. Upload a PDF or image, inspect extracted values against page evidence, and resolve uncertain results in a human review queue. The React dashboard uses a FastAPI backend with SQLite or PostgreSQL and a separate filesystem for document artifacts.

**Status · 28 December 2026:** The CPU workflow is available for synthetic demonstrations. Real Patram inference requires an authorized GPU backend. The local machine did not meet the GPU requirements, and the separate GPU deployment has not yet been verified here. Passing CI is not proof of a live Render rollout or real model generation.

## How the pipeline works

1. Validate upload size and format, run available security checks, and stop blocked or quarantined documents.
2. Render pages, read text and OCR, and extract candidate fields with the selected reader.
3. Compare field values to document evidence, formats, cross-field checks and independent reads where available.
4. Record decisions, source regions, model mode and review corrections. Check each document's execution mode; dashboard status is not evidence for an individual document.

The [18-document synthetic CPU run](reports/REAL_BENCHMARK_REPORT.md) returned 21 correct outcomes for 22 requested fields. Shared OCR evidence required review or abstention on every scan (0% automatic acceptance). The mixed Hindi-English total was missed. These are regression results, not a held-out accuracy estimate. The historical StressBench table below uses supplied predictions.

---

## Core Decision Guarantee

The policy records a decision and reasons for each extracted field. Documents can also be quarantined before extraction.

| Decision | Meaning |
|---|---|
| `ACCEPT` | Evidence is grounded, format & cross-field checks pass, verification agrees, and calibrated risk is within threshold. |
| `SEND_FOR_REVIEW` | Conflicting, weak, invalid, or suspicious evidence (including prompt-injection indicators or confusable chars) requires human verification. |
| `ABSTAIN` | Field is missing, unreadable, model abstained, or risk exceeds the review ceiling. |

High-risk content can trigger blocking or quarantine. The demo container does not include ClamAV. To make successful malware scanning mandatory, provision the scanner and current signatures before enabling `REQUIRE_CLAMAV=true`.

---

## Quick Start (Local Development)

### 1. Backend (FastAPI + SQLite)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt PyYAML
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Optional: generate demo documents & PatramGuard-StressBench
python -m scripts.generate_demo_and_stress_docs
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```
Health check: `http://127.0.0.1:8000/health`  
API docs (Swagger): `http://127.0.0.1:8000/docs`

### CPU OCR on Windows (Python 3.11)

From the repository root, install the optional CPU packages in your existing virtual environment. Stop the API before changing its environment. Alternatively install the Tesseract executable on the host and select `OCR_ENGINE=tesseract`.

```powershell
.\.venv\Scripts\python.exe -m pip install rapidocr-onnxruntime==1.4.4 opencv-python==5.1.0.95 onnxruntime==1.32.0 pyclipper==1.4.0 shapely==2.2.0 tqdm==4.70.2
.\.venv\Scripts\python.exe -m pip check
$env:OCR_ENGINE="rapidocr_onnxruntime"
.\.venv\Scripts\python.exe -m scripts.benchmark_ocr --engine rapidocr_onnxruntime --output results/cpu_ocr_validation.json
.\.venv\Scripts\python.exe -m evaluation.cpu_validation
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

These commands use CPU only. Select `OCR_ENGINE=none` to test the missing-OCR review policy. The Tesseract option also requires its native executable. Install Ruff 0.5.4 and PyYAML for the local CI checks in the master report.

### 2. Frontend (React + Vite + TypeScript + Recharts)
```powershell
cd frontend
npm ci
npm run dev
```
Run the frontend in a second terminal using Node.js 22.12+ and open `http://localhost:5173`. Keep the development server on loopback. Start with the bundled sample invoice and inspect Results, Evidence and Review.

### 3. Connecting Real BharatGen Patram 1.5 – 7B
**Option A — existing GPU server:** use an authorized, private, OpenAI-compatible multimodal vLLM deployment serving [BharatGen Patram 1.5–7B](https://huggingface.co/bharatgenai/Patram1.5-7B). Set these values on the **backend**, replacing the example host. Both base URLs and URLs ending in `/v1` are supported.

```env
PATRAM_MODE=vllm_endpoint
PATRAM_ENDPOINT_URL=https://gpu.example.invalid/v1
PATRAM_MODEL_ID=bharatgenai/Patram1.5-7B
```

Set `PATRAM_API_KEY` privately in the backend environment when authentication is required. Never put credentials in URLs, the frontend, screenshots or Git. The GPU host handles gated weights; do not send a Hugging Face token as the inference service key. Real document extraction transmits document content to this server. Use an approved processor only.

**Option B — local Transformers:** on an approved CUDA host, install compatible PyTorch, Transformers, Accelerate and Hugging Face Hub versions, obtain model access, and inject `HF_TOKEN` privately. Review the pinned model code before allowing remote code execution. The application checks local hardware and memory before loading weights.
```env
PATRAM_MODE=transformers
PATRAM_MODEL_REVISION=02bef1fe7f87ee19288aacca852a7314567e3d96
```

### Verify Patram on the dashboard

Restart the backend after configuration changes. Open **Overview → Patram and system details → Verify Patram**. This is an administrator operation. The hosted workspace uses the operator session; protected API-only clients must supply their admin credential independently.

| State | What it proves |
|---|---|
| Inactive | The test reader is selected or model prerequisites are missing. CPU OCR is separate. |
| Unverified | The adapter is configured, but no image challenge has passed in this process. |
| Active | The adapter correctly read a random invoice number from a generated image within the past five minutes. No customer document is used. |
| Check failed / Recheck | Generation failed, the model ID or answer did not match, or the check expired. Inspect the reason and verify again. |

The remote check requires the configured model ID in both `GET /v1/models` and the `POST /v1/chat/completions` response. It checks behavior, not the identity of the deployed weights. Explicit real modes never silently substitute the test reader. Verification is process-local and expires on restart. A later inference error invalidates a passing check.

### Release checks

- `GET /health` checks liveness. `GET /ready` checks database access, temporary upload writes, OCR discovery and required scanner availability. Neither runs Patram.
- `GET /api/v1/system/readiness` checks the selected model adapter without generating output. `POST /api/v1/system/patram/verify` runs the image challenge. `GET /api/v1/system/status` reports the last result under `model.verification`.
- [CI](.github/workflows/ci.yml) runs backend and frontend checks, security audits, a Docker invoice OCR workflow and a synthetic PostgreSQL restore. The Linux release uses `requirements-release.txt` for a pinned upstream Pillow security fix. Local development dependencies are not the production image.
- After deployment, run [Verify Render deployment](https://github.com/HARIScyber/PatramGuard-AI/actions/workflows/verify-render.yml) on main. An old browser username prompt is not the new hosted login. Follow the [rollout instructions](docs/deployment_guide.md#verify-a-rollout).
- Before using real customer documents, verify durable storage and coordinated restoration of records and files, access isolation, authorized inference, monitoring and accuracy on representative data.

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
- `clean_invoice.pdf` — Clean GST invoice with evidence and crops. Missing OCR prevents automatic acceptance.
- `conflicting_invoice.pdf` — Math mismatch & duplicate total (triggers `SEND_FOR_REVIEW` & human review workflow)
- `prompt_injection_invoice.pdf` — Visible + hidden white-on-white injection (triggers SecurityAgent alerts & quarantine)
- `blurred_receipt_scan.png` — Blurred receipt for checking recognition and abstention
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

## Colab validation status

The Colab workflow is separate from deployed GPU inference. Earlier source archives and reports describe historical snapshots. See the [Colab readiness audit](reports/COLAB_READINESS_AUDIT.md) before using a notebook.

## License
MIT License — see [LICENSE](LICENSE). Model weights `bharatgenai/Patram1.5-7B` are licensed Apache-2.0 by BharatGen.
