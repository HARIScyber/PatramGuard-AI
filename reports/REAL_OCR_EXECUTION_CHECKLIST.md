# Real OCR Execution Checklist

| Check | Status | Evidence / next action |
|---|---|---|
| Local Tesseract availability | BLOCKED | `tesseract` is not installed on this Windows host. |
| Colab Tesseract installation | NOT_RUN | Notebook installs `tesseract-ocr` with apt. |
| Python bridge and PDF/image dependencies | PASS | `pytesseract`, Pillow and PyMuPDF are included in root requirements. |
| Multi-page PDF OCR | NOT_RUN | Notebook uses `datasets/demo/clean_invoice.pdf`. |
| Raster image OCR | NOT_RUN | Notebook uses `datasets/demo/blurred_receipt_scan.png`. |
| Genuine OCR quality metrics | NOT_RUN | Run `scripts.benchmark_ocr --engine tesseract`; inspect summary for executed_count, CER/WER and field accuracy. |
| Result artifact checksums and redaction | PASS | Collector omits document text, field values and source filenames; validator requires SHA-256. |

Execution evidence must include `ocr_validation.json` with `COMPLETED` and successful rows, plus `ocr_benchmark.json` with measured cases. Never infer successful OCR from install completion.
