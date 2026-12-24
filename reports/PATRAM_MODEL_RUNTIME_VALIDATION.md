# Patram Model Runtime Validation

**Assessment date:** 2026-12-24
**State:** `RUNTIME_NOT_EXECUTED` — official instructions reviewed; no GPU, gated model access, package environment, or inference endpoint is available in this checkout.

## Official execution paths reviewed

The current official Hugging Face model card (reviewed 2026-12-24) documents:

- Transformers with `AutoProcessor` and `AutoModelForImageTextToText`, `trust_remote_code=True`, BF16, and greedy example generation. Its tested package versions are PyTorch 2.10.0 and Transformers 4.57.6, plus torchvision, accelerate, einops, Pillow, and huggingface_hub.
- vLLM through a normal `vllm serve` example and a more specific quick-start that downloads the model repository (about 16 GB) and starts its included `vllm_patch/launch_vllm.sh` script. That custom patch path is the safer first serving candidate until tested against the exact model revision. The official card does not establish which installed vLLM releases are compatible with the patch.
- The repository is gated: access conditions must be accepted, and authentication is required where the account has not otherwise been granted access.

The current `c852285` local backend Transformers adapter now uses `AutoModelForImageTextToText`, matching the model-card class. Neither that adapter nor the repository-provided vLLM patch has been executed on a GPU in this environment. Directly starting stock `vllm serve` should not be treated as proven compatibility; the served identity and image request format must be checked after startup.

## Compatibility plan after a GPU is authorized

1. Record the GPU, driver, CUDA runtime, Linux image, available VRAM/RAM/disk, and Python version before downloading weights.
2. Use an isolated Python environment. First reproduce the model-card Transformers versions on a 48 GB host and run the official example with a pinned model revision.
3. In a separate environment/container, inspect the downloaded model's vLLM patch README, launch script, dependency pins and API implementation. Run its own sample client before connecting PatramGuard.
4. Compare the actual served model ID, multimodal payload contract, output schema, memory use and latency. Only mark the backend ready after model load and a real image inference succeed.
5. Evaluate quantization only if model-specific code and vision components explicitly support it; no quantized route is assumed here.

## Current local prerequisites

- `nvidia-smi`: unavailable in this Windows checkout.
- Python: 3.11.9.
- PyTorch / Transformers / pytesseract / RapidOCR / PaddleOCR: not installed in the current Python environment.
- Hugging Face credentials and `PATRAM_ENDPOINT_URL`: not present in the documented local setup; credentials were not inspected or requested.
- Official model repository access: not verified for the user account.

Do not download model weights or report runtime compatibility until the host has sufficient GPU and storage and the user has authorized access to the gated repository.

## Sources

- [Official Patram 1.5 model card — Transformers and vLLM instructions](https://huggingface.co/bharatgenai/Patram1.5-7B)
