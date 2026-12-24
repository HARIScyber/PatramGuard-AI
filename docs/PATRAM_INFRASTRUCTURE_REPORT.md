# Patram Infrastructure Report

## Current machine

- Windows, Python 3.11.7.
- RAM: 7.74 GB total; approximately 0.75 GB available during the check.
- CUDA GPU: unavailable; `torch.cuda.is_available()` returned `False`.
- Docker daemon: unavailable.
- Tesseract and other OCR engines: unavailable.
- Proxy variables: not configured.
- DNS for `huggingface.co`: resolved IPv6 addresses.
- HTTPS requests to `huggingface.co`, `hf.co` and `cdn-lfs.huggingface.co`: failed from the restricted environment.
- Git LFS: installed (`3.6.1`).
- Free-drive values were not exposed by the restricted PowerShell drive query; full model download was not attempted.

## Options

| Option | Genuine inference | Requirements | Privacy/cost |
|---|---|---|---|
| Current PC | No | GPU, substantially more RAM, authenticated model access and OCR runtime | Private but not viable now; no purchase made |
| Authorized cloud GPU | Yes | CUDA GPU, approximately 16+ GB system memory, model storage, HF login and compatible PyTorch/Transformers | Variable cost; document residency and retention must be approved |
| Trusted vLLM endpoint | Yes | Endpoint must advertise `bharatgenai/Patram1.5-7B` at `/v1/models` and expose authenticated `/v1/chat/completions` | Simplest application integration; provider trust, TLS and data-retention review required |
| HF Inference Provider | Not currently assumed | Official model page currently indicates no deployed provider | Must be rechecked after login; no paid service created |

## Recommendation

Use an authorized GPU host or a trusted internal vLLM endpoint. Keep model weights and OCR dependencies in an isolated environment rather than upgrading the PatramGuard application environment blindly. Do not run `hf download` or `git lfs pull` on the current PC until storage, access and user approval are confirmed.

The official model card documents Transformers with `AutoProcessor`, `AutoModelForImageTextToText`, `trust_remote_code=True`, greedy decoding and vLLM serving. The project smoke test follows that interface.
