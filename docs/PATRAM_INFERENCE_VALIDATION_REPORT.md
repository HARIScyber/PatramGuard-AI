# Patram Inference Validation Report

## Current result

**Genuine inference: NOT EXECUTED.**

The current host has no CUDA GPU, insufficient memory for the reported approximately 14.45 GiB weights, no authenticated HF CLI session, no token in the Codex process and no trusted endpoint. The environment also blocked HTTPS socket access with `WinError 10013`. No model weights were downloaded and no mocked response was reported as genuine.

## Prepared validation script

```text
python scripts/run_patram_smoke_test.py --image datasets/demo/blurred_receipt_scan.png
```

The script:

- Uses `Settings` for the configured model ID and revision.
- Uses the secure Hugging Face credential store or environment without printing credentials.
- Loads `AutoProcessor` and `AutoModelForImageTextToText` with `trust_remote_code=True`.
- Performs a single image-based deterministic request.
- Records model ID, revision, device, latency and actual response.
- Returns `BLOCKED` before loading when readiness checks fail.
- Returns `FAILED` for real loading/inference errors; it never falls back to mock output.

## Required evidence for completion

Run the smoke test on an authorized GPU or trusted endpoint, preserve its JSON output, then run the document workflow with the same model revision. Verify field values against independent source evidence before classifying Milestone C as complete.
