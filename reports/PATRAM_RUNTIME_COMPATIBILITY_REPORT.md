# Patram Runtime Compatibility Report

## Official model facts

The official model card for [`bharatgenai/Patram1.5-7B`](https://huggingface.co/bharatgenai/Patram1.5-7B) identifies:

- 7.8B parameters and BF16 safetensors.
- Vision encoder `google/siglip2-so400m-patch14-384`.
- Language decoder `allenai/Olmo-3-7B-Instruct`.
- 32,768-token context.
- Custom Patram processor/model code requiring `trust_remote_code=True`.
- Three weight shards listed at approximately 5.35 GB, 5.36 GB and 4.81 GB.
- A gated repository; access conditions must be accepted before file download.
- Official Transformers instructions tested with `torch==2.10.0` and `transformers==4.57.6`.
- Official vLLM and SGLang instructions, including a repository-provided `vllm_patch` launch path.

## Current environment

```text
Python 3.11.7
torch 2.7.1+cpu
transformers 5.17.0
accelerate not installed
CUDA unavailable
```

The current environment is not the official tested dependency set and has no CUDA runtime. It must not be used for a model-load attempt.

## Compatibility matrix

| Runtime option | Technical status | Local laptop result | Recommendation |
|---|---|---|---|
| Transformers BF16 | Official path exists; needs the model's custom code and tested dependency versions | Impossible: no CUDA and insufficient RAM | Run only on an authorized GPU host in an isolated environment |
| Transformers 8-bit | Not established by the official card for this exact model and vision stack | Not tested | Do not assume it works; validate on GPU only after architecture compatibility is proven |
| Transformers 4-bit | The model card exposes quantization links, but does not prove a local 4-bit vision runtime for this repository | Not tested | Treat as experimental until a real load and image inference pass |
| Generic vLLM | The card provides vLLM instructions, but also ships a model-specific patch path | Not tested locally | Prefer the official Patram `vllm_patch` launch procedure on Linux |
| SGLang | Official model-card launch instructions exist | Not tested locally | Alternative only after image request and model identity validation |
| CPU BF16 | Weight size alone exceeds practical local memory and image inference adds overhead | Impossible on this host | Do not attempt |

Weight quantization is not a proof that the vision encoder, processor, KV cache and runtime fit. A quantized deployment is valid only after actual model load, image inference, memory and latency evidence are captured.

## Recommendation

Use a dedicated Linux GPU environment with at least 24 GB VRAM preferred, 32 GB system RAM, CUDA-compatible drivers and an isolated environment pinned to the model card's tested versions or the exact official Patram deployment package. Do not change the existing backend environment to force compatibility.
