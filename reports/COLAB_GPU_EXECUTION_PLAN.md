# Colab GPU Execution Plan

**Prepared:** 2026-12-25 IST
**Classification:** `LOCAL_MVP`
**Current repository:** `phase5/ocr-verification-and-ci` at `b48bc98`

## Scope

Use a free, interactive Google Colab runtime only. The user connects the runtime, authorizes Colab and Hugging Face access, and approves cell execution. No paid resource, account, public API endpoint, reverse tunnel, or persistent service is created.

## Prepared sequence

1. Record OS, Python, RAM, disk, CUDA, GPU, VRAM, driver, and PyTorch.
2. Stop on unavailable or insufficient hardware. A 16 GB device is rejected; 24 GB is only a constrained single-request test; 40+ GiB with adequate free memory and disk is preferred.
3. Read the `HF_TOKEN` Colab Secret without printing or serializing it. Verify access and pin the repository SHA.
4. Install model-card-tested PyTorch 2.10.0 / Transformers 4.57.6 plus pinned OCR/support packages only after the GPU gate.
5. Upload the sanitized source ZIP and checksum; verify paths, manifest hashes, and secret patterns before extraction.
6. Run Tesseract on a raster image and PDF pages. CER/WER stay null unless an explicit ground truth is supplied.
7. Inspect the official model config and README at the pinned revision.
8. Download once after all gates. Run official `AutoProcessor` + `AutoModelForImageTextToText` BF16 inference; record revision, latency, and peak GPU memory.
9. Pass genuine output plus OCR text through existing verification, risk, and decision components. This does not claim the current application model adapter, DB, authentication, ownership, or Redis integration.
10. Run the PatramGuard model smoke test and selected backend/security checks; export only redacted status/metrics with manifest and checksums. Import locally only into a new, empty `reports/colab_gpu/` destination.

## Colab and Antigravity

The user opens `colab/patramguard_colab_gpu.ipynb`, chooses a free GPU runtime if available, adds `HF_TOKEN` as a Colab Secret, and executes cells. The official Colab-integrated Antigravity CLI is opened from the command palette. Sign-in and execution approval remain user actions. Its prompt in `colab/README.md` restricts it from revealing tokens, bypassing the GPU gate, switching models, or creating public tunnels.

## Gates and stop conditions

- Missing CUDA, under 20 GiB GPU total/free thresholds, low host RAM/disk, failed gated access, incompatible runtime versions, failed model load, or invalid generation each produce an explicit status and non-success exit.
- Do not repeat model downloads after failure; preserve and export the exact redacted blocker report.
- Free Colab GPU type and quotas are not guaranteed. Availability and session duration vary; notebook preparation is not a promise of a working allocation.
- The current `c852285` local Transformers adapter uses the official `AutoModelForImageTextToText` class. Direct inference and the adapter smoke test are reported separately; the smoke test must actually succeed before adapter validation is claimed.

## Anticipated resources

Model weights are approximately 14.45 GiB per the earlier repository audit; the current official card documents a 7.8B VLM. Allow at least 32 GiB free disk before download. One 24 GiB GPU may work in restricted batch-one settings but is not guaranteed; 40+ GiB is the safer target. Concurrency is not tested or claimed.
