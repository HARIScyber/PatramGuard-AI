# Milestone C Patram Model Inference Report

## Official model investigation

The official [BharatGen Patram1.5-7B model card](https://huggingface.co/bharatgenai/Patram1.5-7B) identifies the model as a 7.8B-parameter vision-language model with a SigLIP2 vision encoder, an OLMo-3-7B-Instruct language decoder, BF16 weights, 32,768-token context and Apache 2.0 licensing. It supports document images, tables, forms, OCR-style transcription, key-value extraction and abstention. The official environment uses Transformers, `trust_remote_code=True`, a Hugging Face token for the gated repository and greedy decoding. The model card also documents an OpenAI-compatible vLLM interface.

## Local investigation

Observed on this machine:

- CUDA GPU: unavailable.
- RAM: 7.74 GB total, approximately 0.80 GB available during the check.
- Model weights reported by the repository: approximately 14.45 GiB safetensors / 7.8B parameters.
- `torch`: 2.7.1 installed.
- `transformers`: 5.17.0 installed.
- `HF_TOKEN`: not configured.
- `PATRAM_ENDPOINT_URL`: not configured.

Local BF16 inference is therefore blocked by hardware and authentication. No real Patram inference was executed or claimed.

## Adapter changes

- Real endpoint and local Transformers modes remain explicit; no failure silently falls back to heuristics.
- Real responses now use strict JSON validation with required `fields`, scalar values, valid page numbers, confidence range checks and rejection of unexpected keys.
- Invalid JSON, empty fields, invalid schema and wrong response envelopes return `INVALID_MODEL_RESPONSE`.
- Endpoint readiness verifies that the configured model identifier is advertised by `/v1/models`.
- Errors expose structured states including `MODEL_UNAVAILABLE`, `MODEL_FAILED`, `INFERENCE_TIMEOUT`, `INVALID_MODEL_RESPONSE` and successful `MODEL_READY` results.
- The local adapter now uses the official `AutoModelForImageTextToText` interface.
- Local Transformers generation now runs in `backend/model/patram_worker.py` under a hard parent-process timeout; request files are temporary and cleaned after execution.
- Model-supplied evidence text is never sufficient by itself for grounding. A value must also be supported by native document text or independently executed OCR; otherwise the field is sent for review.
- Model confidence below `0.5` forces review rather than automatic acceptance.

## Deployment options

| Option | Practical requirement | Privacy/cost note |
|---|---|---|
| Local GPU | NVIDIA GPU with substantial VRAM, model weights, compatible Transformers/PyTorch and HF access | Best document privacy; hardware cost is external to this repository. |
| Cloud GPU | GPU instance, image/model download and secret-managed HF access | Variable hourly cost; document residency and retention must be controlled. |
| Trusted vLLM endpoint | OpenAI-compatible `/v1/models` and `/v1/chat/completions`, exact model ID, TLS and secret-managed API key | Easiest application integration; requires provider trust and network/privacy review. |

No resources were purchased and no paid service was created.

## Inference evidence

There is no genuine Patram inference evidence for this milestone. The existing mock/heuristic adapter remains explicitly labelled test-only. Mocked endpoint tests cover failure handling and schema validation only; they are not model validation.

The recovery check also confirmed that `HF_TOKEN` was not available to the Codex process, no GPU was present, and no trusted endpoint was configured. Model download was intentionally not attempted.
