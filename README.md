# PatramGuard AI

**Local validation · 25 December 2026** — [Completion report](reports/MASTER_COMPLETION_REPORT.md) · [CPU benchmark](reports/REAL_BENCHMARK_REPORT.md) · [CI evidence](reports/CI_VALIDATION_REPORT.md)

The local application supports PDF and image uploads, CPU OCR, field verification and reviewer corrections. Both backend environments passed 113 tests each. Genuine BharatGen Patram 1.5-7B inference remains blocked. No hosted CI run was found for the base commit.

The 18-document synthetic CPU benchmark returned 21 correct outcomes for 22 requested fields, including two expected no-answer cases. The shared OCR source required review or abstention on every scan. Automatic acceptance coverage was 0%. The mixed Hindi-English total was missed.

The available model adapters are Transformers and vLLM. Automatic selection here used the explicitly labeled `heuristic_test_only` reader. Check each document's recorded mode. The historical StressBench results below use supplied predictions.

---

## Core Decision Guarantee

The policy records a decision and reasons for each extracted field. Documents can also be quarantined before extraction.

| Decision | Meaning |
|---|---|
| `ACCEPT` | Evidence is grounded, format & cross-field checks pass, verification agrees, and calibrated risk is within threshold. |
| `SEND_FOR_REVIEW` | Conflicting, weak, invalid, or suspicious evidence (including prompt-injection indicators or confusable chars) requires human verification. |
| `ABSTAIN` | Field is missing, unreadable, model abstained, or risk exceeds the review ceiling. |

Malicious files (active PDF JavaScript, Launch actions, YARA critical hits, hidden critical prompt injection, or ClamAV malware detections) are **blocked and quarantined** before automatic acceptance.

---

## Quick Start (Local Development)

### 1. Backend (FastAPI + SQLite)
```powershell
cd "d:\Project A\PatramGuard-AI"
pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Optional: generate demo documents & PatramGuard-StressBench
python -m scripts.generate_demo_and_stress_docs
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```
Health check: `http://127.0.0.1:8000/health`  
API docs (Swagger): `http://127.0.0.1:8000/docs`

### CPU OCR on Windows (Python 3.11)

The validation environment inherited the existing Python installation with the project requirements, NumPy, Pillow, OpenCV headless and ONNX Runtime. Use a project virtual environment for the optional OCR packages. Do not recreate an existing environment unnecessarily.

```powershell
python -m venv --system-site-packages .venv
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
PATRAM_MODEL_REVISION=02bef1fe7f87ee19288aacca852a7314567e3d96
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

The Colab workflow is prepared for CPU OCR and separately gated genuine Patram inference. Local CPU results are separate. Use the new source archive under `colab/artifacts/validation/` with its matching checksum for this working tree. The top-level archive and earlier reports describe a previous snapshot. No Colab OCR/GPU/model run or full authenticated API integration has been evidenced yet; project classification remains **LOCAL_MVP**. See [Colab readiness audit](reports/COLAB_READINESS_AUDIT.md) and [remaining tasks](reports/FINAL_REMAINING_TASKS.md).

## License
MIT License — see [LICENSE](LICENSE). Model weights `bharatgenai/Patram1.5-7B` are licensed Apache-2.0 by BharatGen.
