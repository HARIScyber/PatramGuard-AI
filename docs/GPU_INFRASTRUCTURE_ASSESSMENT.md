# GPU Infrastructure Assessment

**Date:** 2026-12-24  
**Model:** `bharatgenai/Patram1.5-7B`  
**Status:** Infrastructure prepared; genuine inference blocked on the current machine.

## Current host

- Windows, Python 3.11.7.
- 7.74 GB total RAM; less than 1 GB available during checks.
- No CUDA GPU and no VRAM.
- Docker daemon unavailable.
- Git LFS 3.6.1 installed.
- Hugging Face CLI 1.30.0 installed but not authenticated.
- HTTPS access to Hugging Face blocked with `WinError 10013`.

The current PC must not download or attempt to load the approximately 14.45 GiB BF16 model.

## Deployment options

| Option | Practical baseline | Cost | Privacy | Decision |
|---|---|---|---|---|
| Current PC | No CUDA GPU; insufficient RAM | No new cost | Strong local privacy | Not viable |
| Authorized cloud GPU VM | NVIDIA GPU with at least 24 GB VRAM preferred, 32+ GB RAM, 30+ GB model/cache storage | Provider hourly/storage charges; exact price depends on region and instance | Requires region, retention and network approval | Viable after approval |
| Authorized GPU notebook | CUDA GPU, persistent storage or repeatable model download, secure HF login | Free or paid tier depending on provider | Do not upload confidential documents without approval | Viable for controlled smoke test |
| Internal vLLM endpoint | Host meeting GPU/memory requirements, TLS, service authentication and `/v1/models` | Internal infrastructure cost | Best for controlled document residency | Recommended production path |
| Hugging Face managed provider | Must verify actual provider deployment for this model | Provider-specific | External processing review required | Not assumed; model page currently says not deployed |

## Official compatibility

The official [model card](https://huggingface.co/bharatgenai/Patram1.5-7B) documents Transformers with `AutoProcessor` and `AutoModelForImageTextToText`, `trust_remote_code=True`, BF16 loading and vLLM serving. It also documents approximately 16 GB of download assets. The project uses the documented model class and keeps service loading lazy.

## Recommendation

Use an approved GPU VM or internal vLLM endpoint. Keep model and inference dependencies in an isolated environment. Do not create paid resources from this repository or download weights to the current Windows machine.
