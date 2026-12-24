# PatramGuard Colab GPU validation

This notebook runs temporary, interactive validation on whatever free Colab GPU Google assigns. It does not create a public service, paid resource, tunnel, or persistent GPU endpoint. Free Colab availability, GPU type, limits, and session life vary; its FAQ says a free runtime can run for up to 12 hours depending on availability and usage. The notebook gates model download on measured hardware and storage.

## Source transfer

`colab/artifacts/patramguard_colab_source.zip` is generated from an explicit allowlist by `colab/scripts/build_source_bundle.py`. It contains backend/evaluation/test/security source, demo fixtures, templates, current project changes, and Colab scripts. It excludes `.git`, `.env`, credentials, model weights, virtual environments, caches, node_modules, downloaded datasets, runtime storage, and private uploads. It includes an internal file manifest with SHA-256 values, and the ZIP has a `.sha256` sidecar. The notebook verifies the sidecar, manifest, paths, hashes, and credential patterns before extraction.

Rebuild it after changes:

```powershell
python colab/scripts/build_source_bundle.py
```

Upload both the ZIP and `.sha256` sidecar through the notebook's file picker. The Colab runtime cannot see `D:` directly. The notebook extracts only into `/content/patramguard_src`.

## Run the notebook

1. Open `patramguard_colab_gpu.ipynb` in Google Colab.
2. Select **Runtime → Change runtime type → T4 GPU** if offered, then connect. Use only free resources under this plan.
3. Run the hardware preflight. A T4 16 GB runtime is classified insufficient and stops before weights. 24 GB is constrained; 40+ GiB is preferred.
4. Add a Colab Secret named `HF_TOKEN` after accepting access to `bharatgenai/Patram1.5-7B`. The notebook reads it without printing it. Do not put a token in a code cell or upload it.
5. Upload the source ZIP and checksum when asked. The notebook checks them before extraction.
6. Run OCR, then the official Patram Transformers path. Do not proceed past a failed gate or repeatedly download weights.
7. The private generated field response is kept only in `/content` for verification. The exported report redacts values and document text.
8. Download the results ZIP and checksum before the Colab runtime disconnects.
9. Locally validate/import without overwriting existing files:

```powershell
python colab/scripts/validate_artifacts.py colab_validation_results.zip --sha256 <sha-from-sidecar>
```

## Antigravity CLI

Colab currently documents an integrated Antigravity CLI. Open the command palette with `Ctrl+Shift+P` (or `Cmd+Shift+P` on macOS) and choose **Antigravity CLI**. Sign-in and any terms/account authorization are user actions. Review the notebook's changes before running cells. If a terminal is available and `agy` is installed by the Colab environment, `agy` opens the CLI; do not install an unofficial copy.

Give it this bounded prompt:

> Inspect `/content/patramguard_src/colab/patramguard_colab_gpu.ipynb` and its scripts. Preserve the notebook structure and model ID `bharatgenai/Patram1.5-7B`. Never display or save `HF_TOKEN`. Do not load weights before the preflight and model-access gates. Do not install incompatible packages blindly. Do not create public tunnels or substitute another model. Run cells only after I approve them, record actual output, and keep mock tests separate from real inference.

Google's official Colab Antigravity example establishes the integrated CLI workflow. A separate VS Code remote notebook-kernel workflow is not assumed or claimed here.

## Runtime details and honest limits

- The model card currently documents `AutoProcessor` and `AutoModelForImageTextToText`, BF16, `trust_remote_code=True`, PyTorch 2.10.0, and Transformers 4.57.6. The notebook pins those plus supporting packages in `requirements-colab.txt`.
- The local application's existing `TransformersPatramAdapter` uses `AutoModelForCausalLM`, so a direct official inference run does not prove that adapter works. The E2E helper passes genuine output into existing verification/risk/decision components but explicitly leaves adapter, database, auth, ownership, and Redis integration unvalidated.
- OCR CER/WER are emitted only when you provide ground truth. No ground truth is invented for demo fixtures.
- Tests are labelled as tests; they do not count as genuine model inference.
- Stop and export blocker evidence if a free GPU is insufficient or gated access fails.

## Antigravity / Colab guidance

- [Google Colab FAQ](https://research.google.com/colaboratory/faq.html)
- [Google Colab Antigravity CLI notebook](https://colab.research.google.com/notebooks/antigravity_cli.ipynb)
- [Official Patram 1.5 model card](https://huggingface.co/bharatgenai/Patram1.5-7B)
