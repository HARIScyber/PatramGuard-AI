# Patram Inference Report

## Result

**Genuine Patram inference: BLOCKED.**

The current host has no CUDA GPU and insufficient RAM. A Hugging Face credential is present in the local secure store, but `hf auth whoami` cannot verify the identity because outbound HTTPS fails with Windows `WinError 10013`. The standalone smoke test returned `BLOCKED` before model loading. No model weights or fabricated responses were used.

## Prepared implementation

- Official `AutoProcessor`/`AutoModelForImageTextToText` path.
- Secure HF credential-store lookup.
- Standalone authenticated service with lazy loading.
- Model identity and revision reporting.
- Strict backend response validation.
- Local worker hard timeout.
- Smoke test with explicit blocked/failed/success states.

## Required genuine evidence

Capture model ID, exact revision, GPU, latency, actual response, response validation, evidence grounding and final decision on an authorized GPU host or trusted endpoint.
