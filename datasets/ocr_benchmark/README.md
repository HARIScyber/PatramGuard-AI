# Synthetic OCR Benchmark Corpus

This corpus is generated locally by `scripts/benchmark_ocr.py`; it contains no
third-party documents or personal data. `manifest.json` stores the ground-truth
text and expected field values. The generator creates clean printed, low-
resolution, blur, skew, noise, faint-text, multi-page, table, handwriting-style
and English/code-mixed samples.

## Reproduce

```text
python scripts/benchmark_ocr.py --output results/ocr_benchmark.json
```

The runner reports per-category CER, WER, field accuracy, latency, execution
status and failure rate. Peak memory is reported only when a supported platform
measurement is available. It never substitutes a mock OCR result: if no real
engine is installed, the output records `OCR_UNAVAILABLE` and metrics remain
unmeasured.

The `handwritten_style` case is a font-style approximation, not a claim of
handwriting support. The `multilingual_code_mixed` case requires a local font
with Devanagari glyphs to render faithfully.
