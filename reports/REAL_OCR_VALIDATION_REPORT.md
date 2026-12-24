# Real OCR Validation Report

**Date:** 2026-12-25 IST
**Windows CPU:** RapidOCR validated; see [measured results](REAL_OCR_EXECUTION_REPORT.md).

## Earlier Colab preparation (not executed)

`colab/scripts/colab_ocr_validation.py` executes actual Tesseract OCR for raster images and rendered PDF pages, records page text, bounding boxes, average word confidence, latency, and engine version in the temporary Colab runtime. The results collector strips text and bounding boxes before export.

CER and WER are computed only when a ground-truth JSON mapping from image/PDF basename to transcription is supplied. No field-level ground truth was available in this checkout, so field accuracy is not reported and the notebook does not claim benchmark accuracy from OCR output alone. Multi-page output retains per-page text locally for evidence comparison.

No OCR executable or Python OCR package was installed on the local Windows machine in the previous check. No Colab session was accessed; there are no measured OCR results yet. The prior `reports/REAL_OCR_EXECUTION_REPORT.md` records the same blocker from the GPU sprint.
