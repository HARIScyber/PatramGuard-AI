# Remaining Infrastructure Blockers

Current status: [runtime update](RUNTIME_UPDATE.md). The older checkout and missing OCR statements below are historical. A GPU host or approved endpoint remains necessary.

**Date:** 2026-12-24

1. **GPU access decision:** No authorized GPU allocation or endpoint is available. User must identify an institutional/approved host or authorize a provider and maximum spend. No resource has been provisioned.
2. **Linux host:** A host matching the recommendation (one L40S 48 GB, 8+ CPU cores, 64+ GiB RAM, 100+ GB persistent disk) must be inspected before model download.
3. **Gated model access:** The user must accept Hugging Face access conditions and authenticate on the authorized host using the secure credential store. Do not provide the token in chat.
4. **Runtime compatibility:** Official instructions were reviewed, but neither Transformers nor the model-specific vLLM patch was executed against this host. Pin revision and dependencies after access.
5. **OCR:** Tesseract/RapidOCR/PaddleOCR are absent; no OCR benchmark script or measured benchmark is present in this checkout.
6. **Current backend integration:** This checkout is at `b48bc98`, not the pasted `c852285` baseline. The stated standalone inference service, Redis-backed controls, and newer access-control work are not present in the files inspected. Integrate only after confirming which source revision is intended.
7. **End-to-end evidence:** No real model output, model revision, latency, GPU memory, OCR metrics, or authenticated real-document workflow has been captured.

The project remains `LOCAL_MVP`. Genuine execution evidence is required before changing that classification.
