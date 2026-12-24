# Real Inference Status

## Final classification

`LOCAL_MVP`

CPU OCR has now executed and passed a live two-page scan check. Genuine Patram inference has not run. See [current evidence](RUNTIME_UPDATE.md); the following baseline predates installation of RapidOCR.

## Historical evidence matrix

| Capability | Evidence | Status |
|---|---|---|
| Backend unit/regression tests | `python -m pytest -q` -> 87 passed, 1 warning | PASS |
| Python compilation | `python -m compileall -q backend tests scripts` | PASS |
| Security scan | Bandit: no issues identified; secret scan: 0 potential secrets | PASS |
| Frontend production build | `npm run build` -> Vite build succeeded | PASS |
| Independent OCR engine | Tesseract/RapidOCR/PaddleOCR absent | BLOCKED |
| OCR benchmark | 10 cases, 0 executed, failure rate 1.0 | BLOCKED |
| CUDA runtime | `torch 2.7.1+cpu`, CUDA unavailable, device count 0 | BLOCKED |
| Patram model load | Not attempted because hardware preflight fails | NOT EXECUTED |
| Genuine Patram response | No real response captured | NOT EXECUTED |
| Real end-to-end workflow | No OCR + model endpoint available | NOT EXECUTED |

## Current smoke result

```text
STATUS: BLOCKED
Reasons:
- No CUDA GPU detected locally.
- System RAM 7.74 GB is below the practical requirement for the approximately 14.45 GiB model weights and runtime.
```

## What is ready

- OCR subprocess boundary, timeout, malformed-output and worker-crash handling.
- Strict model response parser and model identity validation.
- Evidence grounding and safe review decisions.
- Standalone inference service with disabled-by-default behavior.
- GPU deployment package and smoke-test tooling.

## What is not proven

- OCR text, boxes, confidence, CER, WER or field accuracy from a real engine.
- Patram model loading, image understanding or structured output.
- Real evidence agreement/contradiction behavior with model output.
- GPU latency, memory, throughput or concurrency.
- Production Redis, TLS, reverse proxy, browser E2E or remote CI deployment.

## Exit criteria for elevation

Do not change the classification until an authorized GPU/OCR host produces preserved evidence for real OCR, real Patram output, model identity, evidence grounding, safe decision handling and an end-to-end test. Passing mocks, installing CUDA, finding model files or reaching an endpoint alone is insufficient.
