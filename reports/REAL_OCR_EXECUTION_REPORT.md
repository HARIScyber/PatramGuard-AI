# Real OCR Execution Report

**Date:** 2026-12-25
**State:** `REAL_OCR_VALIDATED` (local CPU, synthetic corpus only)

RapidOCR 1.4.4 ran 11/11 cases, including a receipt and two-page raster PDF. Mean CER 2.10%; mean WER 12.65%; 11/11 expected totals matched; mean latency 3182.8 ms per case. A malformed image returned `OCR_INVALID_IMAGE`. See [runtime update](RUNTIME_UPDATE.md) and [machine-readable evidence](../results/ocr_cpu_validation.json).

## Historical baseline before the local OCR installation

The synced `c852285` checkout contains OCR execution in `backend/verification/ocr_reader.py`, an isolated worker, and `scripts/benchmark_ocr.py`. The local Python environment has neither `pytesseract`, RapidOCR, nor PaddleOCR installed; no Tesseract executable was found. The repository's benchmark previously measured 0 of 10 cases on this host, so no CER, WER, field accuracy, latency, confidence, or failure-rate result is available here.

The existing VerificationAgent now invokes the OCR abstraction and records source, engine/version, status, agreement, and error metadata. The synthetic benchmark can measure OCR when an actual engine is available. Native PDF text extraction remains distinguishable from OCR.

The Colab workflow installs Tesseract in the temporary runtime, runs image/PDF OCR, and exports only redacted metrics. It has not run; no OCR validation is claimed.
