# OCR Integration Report

## Implemented

`VerificationAgent` now calls `read_image_with_ocr()` for a field crop when available, otherwise for the relevant rendered page image. OCR is separate from the PyMuPDF/native text reader and is never reported as independent when it did not execute.

Persisted verification metadata includes:

- OCR engine and version.
- Raw OCR text, extracted field value and structured OCR error code.
- `ocr_available`, `ocr_executed` and `ocr_execution_status`.
- OCR error or empty-output state.
- Page-versus-field-crop source, source page and crop path.
- OCR-extracted field value and agreement with model output.
- Native-reader value/agreement separately from OCR.
- Selected verification method, disagreement and decision/risk effects.

## Runtime statuses

`EXECUTED`, `UNAVAILABLE`, `FAILED`, `NO_OUTPUT` and `NO_SOURCE` are distinct. Successful OCR with a disagreement selects the OCR value for independent comparison and raises review/risk signals; unavailable OCR does not create a false independent-verification claim.

The configured `OCR_UNAVAILABLE_POLICY` is applied when OCR is unavailable, fails, returns no output or has no source. `review` escalates safely, `abstain` refuses the field, and `allow_native` preserves legacy native-reader behavior for explicitly chosen non-production workflows.

## Tests

`tests/test_ocr_integration.py` covers successful execution, unavailable engine, failed execution, empty output, conflicting OCR/model values, safe-policy behavior, structured OCR failure codes, metadata persistence, shared-reader labeling, page selection and incorrect crop handling. The full backend suite passes with 68 tests.

## Limitation

The current host has no confirmed installed OCR engine in the normal configuration, so no real local OCR output is claimed. The tests verify the executable integration contract with controlled `OCRResult` values. Install and run PaddleOCR, RapidOCR or Tesseract on a validation host before claiming OCR quality metrics.
