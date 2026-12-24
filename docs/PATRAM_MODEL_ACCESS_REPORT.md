# Patram Model Access Report

**Date:** 2026-12-24  
**Repository:** `bharatgenai/Patram1.5-7B`  
**Validation branch:** `phase5/ocr-verification-and-ci`

## Verification result

| Check | Result | Evidence |
|---|---|---|
| HF CLI installed | YES | `hf --version` returned `1.30.0` |
| HF CLI authenticated | NO | `hf auth whoami` returned `Error: Not logged in` |
| `HF_TOKEN` in Codex process | NO | Environment presence check returned false |
| Repository metadata via Python API | NOT VERIFIED | Socket access failed with `WinError 10013` |
| Repository publicly visible | YES | Official model page is reachable through the documentation browser |
| Gated conditions accepted | UNKNOWN | Requires authenticated account check |
| Repository files downloadable | UNKNOWN | No authenticated file request was possible |
| Model download authorized | UNKNOWN | No download was attempted |

The official [Patram1.5-7B model card](https://huggingface.co/bharatgenai/Patram1.5-7B) documents Image-Text-to-Text Transformers and OpenAI-compatible vLLM usage. It identifies Apache 2.0 licensing, 7.8B parameters, BF16 weights, a 32,768-token context, SigLIP2 vision encoder and OLMo-3-7B-Instruct decoder. The page currently states that the model is not deployed through an Inference Provider; a dedicated vLLM deployment or authorized GPU is therefore required for this project.

## Secure next step

Run this interactively in the user's authorized PowerShell terminal; do not paste the token into chat or repository files:

```powershell
hf auth login
hf auth whoami
python -c "from huggingface_hub import HfApi; print(HfApi().model_info('bharatgenai/Patram1.5-7B', files_metadata=False).id)"
```

The application now checks the environment and the Hugging Face secure credential store through `Settings.effective_hf_token`; it never logs the token.
