# PatramGuard local runtime update — 2026-12-25 IST

Working tree on `phase5/ocr-verification-and-ci`, base `f395473`. This report supersedes older local OCR and checkout claims. Overall status: **LOCAL_MVP**. CPU OCR was validated independently, not the Patram model.

## Measured OCR

Windows, Python 3.11.7, RapidOCR ONNX Runtime 1.4.4, ONNX Runtime 1.32.0. A project-local virtual environment inherited installed application packages via `--system-site-packages`; no system package was upgraded. Use the virtual environment interpreter to start FastAPI.

```powershell
.\.venv\Scripts\python scripts/benchmark_ocr.py --engine rapidocr_onnxruntime --output results/ocr_cpu_validation.json
```

[Raw results](../results/ocr_cpu_validation.json): 11 synthetic documents, 12 pages, 0 failed documents. Mean per-document character error rate 2.10%, word error rate 12.65%, elapsed time 3182.8 ms including worker startup (excluding fixture generation and PDF rendering). The only scored field was total_amount: 11/11 exact matches. There were 27 line boxes with confidence min/median/max 0.914/0.992/0.999. A separate invalid image returned OCR_INVALID_IMAGE.

Blurred text had 83.33% word error, table text 30.77%, mixed-language text 25%. Confidence is not a guarantee of correctness. The corpus is too small to generalize to real invoices, handwriting, languages or other fields.

## Local application

Live HTTP via the Vite proxy: synthetic image-only two-page PDF uploaded and extracted (200/200), then results and evidence retrieved. OCR ran once per page (3350.45 and 2915.66 ms). Invoice number and total were on page 1; tax was on page 2. All three went to review, none accepted. The generated test upload was removed. This exercised local development mode, not production authentication, Redis or Patram.

Scans use OCR before the text safety check. Native text remains separate. The heuristic reader cannot independently verify its own OCR. Financial differences now trigger review even when strings are similar. Model configuration alone is not an inference result.

## Validation

- `.\.venv\Scripts\python -m pytest -q --tb=short` with temporary storage and SQLite: 95 passed, one Starlette TestClient deprecation warning, 61.33 seconds. Includes one real RapidOCR upload test. Service and model doubles test behavior, not real inference.
- `python -m compileall -q backend tests scripts evaluation inference_service`, `python -m bandit -r backend inference_service evaluation scripts -ll -q`, `python scripts/secret_scan.py`, `git diff --check`: exit 0.
- Frontend: `tsc --noEmit` and `npm.cmd run build` passed. Vite warned about the 593.05 kB JavaScript bundle. No frontend test script or browser workflow was run.
- [GPU validator](runtime_gpu_check.json): exit 2, CUDA unavailable, PyTorch 2.7.1+cpu. HTTP health is not GPU readiness.

## Remaining work

1. Supply an authorized GPU host or a trusted inference endpoint. Verify gated access on that host, review the pinned model code, and record a real image response, revision, latency and peak VRAM. No cloud resources were provisioned.
2. Validate the service against that model. It rejects multiple images rather than silently processing only the last. A timeout retains the concurrency slot until work finishes; terminating a hung model requires a supervised worker. Test multipage Patram, failures and recovery before deployment.
3. Validate authenticated upload, OCR, Patram, cross-page evidence, reviewer actions and ownership together. Exercise live Redis, production storage, TLS and browser workflows. Test a broader labeled corpus.
4. Review local changes before publishing. The existing Colab ZIP predates these changes; rebuild and verify it before any authorized upload. No commit or push was made.
