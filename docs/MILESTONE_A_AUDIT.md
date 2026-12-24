# Milestone A Audit

**Date:** 2026-12-24  
**Branch:** `phase5/ocr-verification-and-ci`  
**HEAD:** `b48bc985fdcd13d6752f7286f55dfaf8e2219999`  
**Scope:** Milestone A only; Milestone B was not advanced in this pass.

## 1. Files inspected

- Git state and all modified/untracked paths.
- `docs/MASTER_EXECUTION_REPORT.md`, `docs/PHASE0_REPOSITORY_DISCOVERY.md`, `docs/DEPENDENCY_SECURITY_REPORT.md`, `docs/SECURITY_AUDIT.md`, `docs/NEXT_DEVELOPMENT_ROADMAP.md`.
- OCR/verification: `backend/agents/verification_agent.py`, `backend/verification/ocr_reader.py`, `backend/verification/independent_reader.py`, `backend/verification/crop_verifier.py`, `backend/verification/evidence_checker.py`.
- Pipeline/errors: `backend/agents/orchestrator.py`, `backend/agents/understanding_agent.py`, `backend/processing/ingestion.py`, `backend/processing/pdf_processor.py`, `backend/processing/errors.py`, `backend/main.py`.
- Decision/evidence: `backend/decision/decision_engine.py`, `backend/risk/risk_scoring.py`, `backend/schemas/models.py`, `backend/database/repository.py`, `backend/api/verification_routes.py`.
- Tests: existing backend tests plus `tests/test_ocr_integration.py`, `tests/test_processing.py`, `tests/test_api_e2e.py`, `tests/test_phase5.py`.

## 2. Files modified for Milestone A

- `backend/config.py`, `.env.example` — OCR timeout and unavailable-policy configuration.
- `backend/schemas/models.py` — raw OCR text, engine version, error code and page/crop metadata.
- `backend/verification/ocr_reader.py` — OCR timeout parameter and structured unavailable/failure/invalid-image/timeout codes.
- `backend/agents/verification_agent.py` — actual OCR call metadata capture and safe-policy propagation.
- `backend/verification/independent_reader.py` — shared native-reader method is no longer named independent.
- `backend/decision/decision_engine.py`, `backend/risk/risk_scoring.py` — safe OCR-unavailable decision/risk handling.
- `backend/api/verification_routes.py`, `backend/api/document_routes.py` — evidence exposure and structured oversized-upload error.
- `backend/agents/understanding_agent.py` — no-renderable-pages invalid-document handling.
- `tests/test_ocr_integration.py`, `tests/test_processing.py`, `tests/test_api_e2e.py` — Milestone A regression coverage and safe-policy expectation.
- `docs/OCR_INTEGRATION_REPORT.md`, `docs/IMPLEMENTATION_PROGRESS.md` — current Milestone A status.

Pre-existing Milestone B changes in the working tree were not overwritten or extended.

## 3. Exact implementation changes

- `VerificationAgent` invokes `read_image_with_ocr()` against the field crop when available, otherwise the selected page image.
- OCR output is stored separately from native PyMuPDF output: raw text, parsed field value, engine/version, execution status, error code, agreement, source page, source crop and safe policy.
- OCR statuses distinguish `EXECUTED`, `UNAVAILABLE`, `FAILED`, `NO_OUTPUT` and `NO_SOURCE`.
- Tesseract receives a bounded timeout; malformed images, timeouts and generic OCR failures return structured OCR codes rather than raising into acceptance.
- OCR unavailable/failure/no-output behavior is configured with `OCR_UNAVAILABLE_POLICY`: `review`, `abstain` or explicit `allow_native`.
- Shared PyMuPDF text in heuristic mode is labeled `pymupdf_native_text_shared`, preventing a false independent-verification label.
- Risk and decision policy force review or abstention according to the OCR safe policy and never silently accept that state.
- Empty renderable-page results and malformed processing failures map to `INVALID_DOCUMENT`.
- Oversized upload responses now include `DOCUMENT_TOO_LARGE`.

## 4. Tests added/updated

- OCR success, raw text and source metadata.
- OCR unavailable, execution failure, empty output and disagreement.
- OCR safe-policy review and abstain outcomes.
- OCR malformed-image and timeout error codes.
- OCR metadata persistence through field serialization.
- Shared native-reader labeling.
- Multi-page source selection and incorrect crop recording.
- Empty renderable document structured failure.
- Clean heuristic E2E now asserts safe review escalation when OCR is unavailable.

## 5. Exact test command/output

Command:

```text
python -m pytest -q
```

Output:

```text
....................................................................     [100%]
68 passed, 1 warning in 27.58s
```

Warning: existing Starlette/httpx TestClient deprecation warning.

## 6. Remaining Milestone A issues

- No independent OCR engine is installed locally (`paddleocr`, `rapidocr-onnxruntime`, `pytesseract` and Tesseract CLI were unavailable). Therefore no real local OCR success output is claimed; integration tests use controlled OCR results and runtime availability tests.
- PaddleOCR and RapidOCR do not yet have a hard execution-timeout wrapper; timeout is enforced for the Tesseract adapter and safe error handling exists for all adapters.
- A real OCR quality benchmark over multiple pages, skew, blur, handwriting and multilingual documents remains unverified.

## 7. Completion decision

**Milestone A implementation: complete and regression-tested.**  
**Genuine end-to-end Milestone A validation: not complete on this machine**, because a real independent OCR engine is unavailable and actual OCR success cannot be demonstrated. Milestone B was not advanced in this pass.
