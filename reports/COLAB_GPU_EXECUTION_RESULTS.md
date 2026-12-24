# Colab GPU Execution Results

**Updated:** 2026-12-25 IST
**Execution status:** `NOT_RUN — waiting for user Colab runtime`

Codex prepared the notebook and scripts locally. No Google account or Colab runtime was accessed, no GPU allocation was observed, and no notebook cell was executed remotely. As a result, this report contains preparation and local validation only; it contains no genuine OCR or Patram inference result.

## Local preparation checks

- Notebook JSON/nbformat validation: passed, 27 cells.
- Colab and GPU validation Python script compilation: passed, 8 scripts.
- Source archive manifest/checksum/secret scan: passed after syncing `c852285`; 121 allowlisted files are in the regenerated ZIP. The digest is in `colab/artifacts/patramguard_colab_source.zip.sha256`.
- Result archive collect/validate/import round-trip: passed in an isolated temporary directory; no result was imported into project reports.
- Local repository pytest after syncing `c852285`: **80 passed, 2 deprecation warnings** (2026-12-25).
- Local secret scan: **0 potential secrets** (2026-12-25).
- Local Tesseract probe: correctly returned `OCR_ENGINE_UNAVAILABLE` because no executable is installed.
- Frontend build: passed in the prior validation turn, with the existing 592.56 kB chunk warning.
- Bandit: recursive run produced no output for over 90 seconds and was interrupted; no result is claimed.

## Remote results

| Check | Result |
|---|---|
| Colab GPU identity / driver / CUDA / VRAM | Not observed |
| Hugging Face access | Not checked from Colab |
| Model download/load | Not attempted |
| Genuine Patram image inference | Not run |
| Tesseract OCR | Not run in Colab |
| CER/WER / field accuracy | Not measured |
| E2E decision and persistence | Not run |

Final classification remains `LOCAL_MVP`.
