# Patram Inference Readiness Report

| Requirement | Status | Evidence / limit |
|---|---|---|
| Official model ID | PASS | `bharatgenai/Patram1.5-7B` retained. |
| Official Transformers class | PASS | `AutoProcessor` + `AutoModelForImageTextToText`, BF16 and `trust_remote_code=True`, aligned with the model card and current app adapter. |
| Model revision pinned | PASS | Notebook resolves configured `main` to Hub `model_info.sha`; inference report records resolved revision. |
| Hardware gates | PASS | Requires 24 GiB total/20 GiB free VRAM, 24 GiB RAM/16 GiB available and 32 GiB free model-cache disk before access/load. T4 16 GiB fails without weight download. |
| Gated Hugging Face access | NOT_RUN | User must accept access and configure Colab Secret `HF_TOKEN`. Token is not printed/written. |
| Genuine Colab inference | NOT_RUN | No model weights were loaded and no inference was claimed. |
| Adapter compatibility | PASS | Existing `TransformersPatramAdapter` uses `AutoModelForImageTextToText`; actual runtime adapter smoke evidence remains NOT_RUN. |
| Full API integration | NOT_RUN | Existing E2E helper calls agents and optional `verify_real_patram.py`; it does not issue authenticated HTTP request or prove persistence. |

## Exact application integration remaining

Run application in an isolated Colab process with `PATRAM_MODE=transformers`, `PATRAM_MODEL_ID=bharatgenai/Patram1.5-7B`, `PATRAM_MODEL_REVISION=<resolved SHA>`, and secret `HF_TOKEN`; configure `OCR_ENGINE=tesseract` and a temporary SQLite/storage root. Create/administer API credentials only in the temporary runtime. Upload the same PDF through the authenticated document upload route, POST `/api/v1/documents/{document_id}/extract` with the user credential, then verify returned model execution metadata, extracted field decisions and persisted DB/audit rows. Also verify unauthenticated and wrong-owner requests are rejected. Use a test client or loopback only; do not publish a tunnel. Record redacted response status, model/revision hashes and DB assertions. Until this runs, full application integration is NOT_RUN.

Classification remains **LOCAL_MVP**.
