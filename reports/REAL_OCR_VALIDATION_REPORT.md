# Real CPU OCR validation | 25 December 2026

**PASS for Windows CPU execution.** RapidOCR ONNX Runtime 1.4.4 executed 18/18 cases across 19 pages in isolated workers. The second run measured mean CER 1.56%, WER 11.50%, mean case latency 2660.04 ms including worker startup, and zero processing failures. Field exact match was 21/22 including two correct no-answer cases. One mixed Hindi/English total was missed. The OCR prefix was garbled and the parser declined to assign a value. The first run scored 20/22 before handling joined labels and switching the mixed-language font to Nirmala.

The printed synthetic ground truth is in datasets/ocr_benchmark/manifest.json. I visually checked the rendered cases against these labels, including the conflicting and missing cases. The handwriting category uses tilted print. It does not measure handwriting recognition. Reference text, whitespace and punctuation affect the error rates. The small, reused corpus is for regression testing only.

Run `.\.venv\Scripts\python.exe -m scripts.benchmark_ocr --engine rapidocr_onnxruntime --output results/cpu_ocr_validation.json`. The JSON saves engine, version, line text, confidence, original-pixel boxes, transformation, status, errors and per-case metrics. Only synthetic inputs were used. The multi-page fixture is an image-only PDF rendered by PyMuPDF. OpenCV handles scale, median filtering, strong vertical projections and small skew. Tall layouts and arbitrary angles still require more validation.

API preprocessing reads each page once. Scans use OCR for text when native text is absent. The decision engine requires review when extraction and verification share the same OCR reading. Tesseract and Colab remain untested locally. Stage B pytest passed 105 tests. See README for environment setup.

## Historical Colab note before this run

**Date:** 2026-12-25 IST
**Status:** `NOT_RUN — notebook prepared, Colab user action required`

`colab/scripts/colab_ocr_validation.py` executes actual Tesseract OCR for raster images and rendered PDF pages, records page text, bounding boxes, average word confidence, latency, and engine version in the temporary Colab runtime. The results collector strips text and bounding boxes before export.

CER and WER are computed only when a ground-truth JSON mapping from image/PDF basename to transcription is supplied. No field-level ground truth was available in this checkout, so field accuracy is not reported and the notebook does not claim benchmark accuracy from OCR output alone. Multi-page output retains per-page text locally for evidence comparison.

No OCR executable or Python OCR package was installed on the local Windows machine in the previous check. No Colab session was accessed; there are no measured OCR results yet. The prior `reports/REAL_OCR_EXECUTION_REPORT.md` records the same blocker from the GPU sprint.
