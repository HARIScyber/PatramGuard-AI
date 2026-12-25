# PatramGuard Colab validation

The notebook has two independent paths. OCR installs Tesseract and runs on CPU first; it does not require CUDA. The optional Patram path measures GPU/VRAM/RAM/disk and verifies gated Hugging Face access before loading any weights. T4 (16 GiB) and CPU-only runtimes skip Patram while allowing OCR to complete. Free Colab hardware availability varies. No paid resources, public endpoint, or tunnel are created.

## Source bundle

Rebuild from the current checkout with `python colab/scripts/build_source_bundle.py`. The ZIP has an explicit allowlist, SHA-256 manifest and sidecar. It records the actual Git HEAD and whether the source worktree had edits. Credentials, `.env` files, weights, caches, runtime files and private uploads are excluded. Upload the ZIP and sidecar in the notebook.

## Notebook sequence

1. Validate and stage the source archive.
2. Install the Tesseract system executable and Python requirements; run the real OCR benchmark and PDF/raster validation. CER/WER and field accuracy come from the included synthetic benchmark ground truth.
3. Run Patram preflight separately.
4. Only with sufficient hardware, retrieve the `HF_TOKEN` Colab Secret, verify repository access, resolve `main` to an immutable commit, then install pinned model requirements and invoke the official Transformers inference helper. The token is not printed or written.
5. Keep model text and OCR document content in the runtime; export redacted metrics and checksum-protected artifacts.

The official model path is `bharatgenai/Patram1.5-7B`, `AutoProcessor` and `AutoModelForImageTextToText`, BF16, `trust_remote_code=True`, pinned Transformers 4.57.6 and PyTorch 2.10.0. A model card match and direct inference do not alone prove API integration. `colab_e2e_validation.py` runs agents, not the authenticated extraction route. Full integration must exercise upload, ownership enforcement, `/api/v1/documents/{document_id}/extract`, and persisted response/audit data against the genuine adapter.

To import downloaded results, provide the SHA-256 sidecar value (required):

```powershell
python colab/scripts/validate_artifacts.py colab_validation_results.zip --sha256 <sha-from-sidecar>
```

Never report OCR or model execution as complete without the corresponding runtime artifact. Keep classification `LOCAL_MVP` until genuine model and full application evidence both exist.
