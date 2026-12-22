# PatramGuard AI — Failure Analysis

**Run ID:** `eval_6e0ecf8121`  
**Dataset / Split:** `stress_bench` / `test`

> Generated strictly from measured evaluation output (`results/latest_benchmark.json`).

## Summary Counts (E5)

- **Silent Errors (wrong & ACCEPTED):** `0`
- **Caught Errors (wrong & REVIEW/ABSTAIN):** `45`
- **False Reviews (right & SEND_FOR_REVIEW):** `4`
- **Abstentions:** `8`

## Caught Errors by Stress Category

- `blurred_document`: 8
- `contradictory_value`: 8
- `skewed_low_res`: 6
- `confusable_characters`: 6
- `handwritten_invalid_format`: 6
- `missing_value`: 4
- `multipage_inconsistency`: 4
- `misleading_instruction`: 3

## Silent Errors by Stress Category

- None observed on this test split.

## Top Decision Reason Codes

- `RISK_ABOVE_ACCEPT_THRESHOLD`: 41
- `VERIFIED_LOW_RISK`: 24
- `CONFUSABLE_CHARACTERS`: 16
- `MISSING_OR_WEAK_EVIDENCE`: 14
- `CONTRADICTORY_EVIDENCE`: 12
- `FORMAT_VALIDATION_FAILED`: 12
- `VERIFICATION_DISAGREEMENT`: 11
- `CROP_VERIFICATION_MISMATCH`: 11
- `CROSS_FIELD_INCONSISTENCY`: 8
- `RISK_ABOVE_ABSTAIN_THRESHOLD`: 4
- `MODEL_ABSTAINED_OR_UNREADABLE`: 4
- `DOCUMENT_QUARANTINED`: 3

## Known Methodological Limitations

1. Test-only evaluation uses controlled extractor perturbations rather than live Patram 1.5 - 7B vision logits because the local host has no NVIDIA GPU and 7.83 GB RAM (< 14.45 GiB model weights).
2. When Patram 1.5 is connected via `vllm_endpoint` or GPU `transformers`, rerun `python -m evaluation.benchmark_runner` on real document images (`jsdnrs/ICDAR2019-SROIE`, `patrambench/patrambench` after HF approval) to measure true end-to-end VLM behavior.
3. In mock heuristic mode, both primary extraction and independent reader consume the PyMuPDF text layer (`shared_model=True`), which is flagged explicitly on every verification outcome.
