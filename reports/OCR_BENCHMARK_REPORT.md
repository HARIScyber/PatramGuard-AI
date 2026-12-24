# OCR Benchmark Report

## Current CPU execution

RapidOCR ran 11/11 cases. See [current results](REAL_OCR_EXECUTION_REPORT.md). The new benchmark returns nonzero on incomplete execution or a failed invalid-image check.

## Previous execution before installing RapidOCR

**Real OCR benchmark: BLOCKED.**

Executed on 2026-12-24 from the working tree at commit `c852285` plus preserved uncommitted changes:

```text
python scripts/benchmark_ocr.py
measured: false
case_count: 10
executed_count: 0
failure_rate: 1.0
mean_cer: null
mean_wer: null
mean_latency_ms: null
field_accuracy: null
process exit: 0
```

The runner generated synthetic images and attempted engine detection, but correctly did not count any case because this host has no Tesseract CLI, `pytesseract`, RapidOCR or PaddleOCR. A successful script exit means the benchmark completed its blocked-state handling; it is not an OCR success.

## Corpus coverage

The synthetic manifest contains clean printed, low-resolution, blurred, skewed, noisy, faint-text, two-page, table, handwritten-style and multilingual/code-mixed cases. It is repository-generated test data, not evidence from private documents or a production corpus.

## Missing evidence

CER, WER, field accuracy, confidence distribution, OCR latency and failure-rate measurements remain unavailable. No real image or PDF page has been OCR-processed on this host. Native PDF text extraction, if available, must remain separate from OCR evidence.

## Required rerun

Install one approved CPU OCR engine on an authorized machine, then run:

```text
python scripts/benchmark_ocr.py --engine tesseract
```

Record the engine version, actual case count, multipage behavior, malformed-document behavior and the generated `results/ocr_benchmark.json`. Mocked OCR tests must not be reported as benchmark evidence.
