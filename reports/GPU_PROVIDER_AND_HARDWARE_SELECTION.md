# GPU Provider and Hardware Selection

**Assessment date:** 2026-12-24
**Project checkout baseline:** `phase5/ocr-verification-and-ci` at `c852285`
**Decision:** prepare for one Linux x86_64 host with one NVIDIA L40S 48 GB, 8+ CPU cores, 64+ GiB RAM and at least 100 GB persistent disk. Do not provision until the user authorizes a provider and spending limit.

## Model and memory basis

The official Patram 1.5 model card describes a 7.8B-parameter vision-language model, SigLIP2 SO400M vision encoder, 32,768-token context, and a gated Hugging Face repository. It gives a Transformers recipe tested with PyTorch 2.10.0 and Transformers 4.57.6, and also documents vLLM. The model's own vLLM instructions include a repository-provided `vllm_patch/launch_vllm.sh`; use that path as the first serving candidate and validate the exact revision rather than assuming generic vLLM compatibility.

Approximate memory planning:

| Component | Estimate / planning note |
|---|---|
| BF16 weights | 7.8B × 2 bytes ≈ 15.6 GB decimal (about 14.5 GiB); this repository's earlier audit measured 14.45 GiB of safetensors. |
| Vision encoder | Included in the model parameter/weight total above; runtime still needs image tensors and intermediate activations. |
| CUDA context, kernels, allocator and workspace | Budget several GiB; exact amount depends on runtime and image dimensions. |
| KV cache | Grows with context and concurrent sequences. The exact architecture configuration and cache policy must be read from the authorized model revision; do not infer capacity from weight size. A 32k context or multiple requests can consume several additional GiB. |
| Host memory and disk | Plan at least 64 GiB host RAM and 100 GB persistent disk for environment, approximately 16 GB model download, cache/temp files, and test artifacts. Keep model cache on persistent disk. |

**24 GB VRAM is a narrow smoke-test option, not the safe default.** After 14.45 GiB of weights, nominal headroom is only about 9.5 GiB before CUDA/runtime overhead, vision activations, cache and image processing. It may work for batch-one, short context with conservative settings, but this cannot be guaranteed without an actual load test. **48 GB is the recommended starting point.** It gives useful headroom for full-precision BF16 inference and image processing, while one GPU should initially be treated as a single-user validation host; concurrency remains unverified.

## Hardware comparison

| GPU | VRAM | Fit for this sprint | Runtime / system notes | Cost evidence |
|---|---:|---|---|---|
| NVIDIA L4 | 24 GB | Marginal smoke test; not preferred for first genuine run | CUDA Linux GPU; vendor cloud configurations exist with 8+ CPU cores and 64+ GiB RAM. Image/context/concurrency must be kept small. | UpCloud currently lists 1× L4, 8 cores, 64 GB RAM at $0.69/hour on demand and $0.68/hour spot; storage/tax terms still apply. |
| NVIDIA A10/A10G | 24 GB | Marginal, same memory constraint as L4 | AWS G5 provides A10G with CUDA and instance choices from 16 GiB host RAM upward; select a larger host-RAM shape if used. | AWS prices depend on region and instance size; check the chosen region's live calculator before authorization. |
| NVIDIA L40S | 48 GB | **Recommended** | UpCloud lists an Ubuntu 24.04 image with NVIDIA drivers/CUDA, 8 cores and 64 GiB RAM. Linux and container support are documented. | UpCloud currently lists 1× L40S, 8 cores, 64 GB RAM at $1.27/hour on demand or $0.95/hour spot, before applicable taxes. Spot interruption makes it unsuitable for unattended validation. |
| NVIDIA A100 | 40/80 GB | Suitable; 80 GB provides the most comfortable A-series headroom | Linux/CUDA; cloud A2 shapes are typically bundled multi-resource instances. Select 64+ GiB host RAM and persistent disk. | No universal comparable rate: provider, region, shape and commitment materially change the total. Obtain a live quote before approval. |
| NVIDIA H100 | 80 GB | Suitable, but likely unnecessary for a single-user validation sprint | Linux/CUDA; generally bundled accelerator-optimized machines with high CPU/RAM and hourly minimums. | No universal comparable rate: provider/region/shape-specific quote required. |

Cloud listing prices are snapshots, not quotes. GPU availability, region, machine charge, persistent disk, egress, taxes, billing minimums, and account eligibility can alter the total. A spot instance may stop unexpectedly. Public notebook tiers (Colab/Kaggle) have variable GPU assignment, VRAM, quotas and session length, so they are acceptable only for a short exploratory run after verifying the allocated device; they are not the deployment target. An institutional server or an already-authorized endpoint is preferred if the user can provide access details through the approved secure channel.

## Resource request for the first validation host

- One dedicated NVIDIA L40S (48 GB VRAM).
- Ubuntu 24.04 LTS x86_64, NVIDIA driver and CUDA-compatible runtime.
- At least 8 CPU cores and 64 GiB system RAM.
- At least 100 GB persistent disk, with model cache and reports on that disk.
- Outbound HTTPS to Hugging Face and package repositories; inbound access restricted to the PatramGuard backend or an SSH tunnel/VPN. Do not expose inference publicly.
- Initial allocation: 3–6 hours for environment inspection, model download/load, smoke inference, and one controlled end-to-end run. More time is needed for benchmarks or service hardening.
- User-managed Hugging Face authorization accepted for `bharatgenai/Patram1.5-7B`; never send the token in chat or commit it.

## Route assessment and decision still needed

1. **Institutional GPU:** best cost/privacy path if an authorized 48 GB+ device is already available. No institutional endpoint or allocation is visible from this checkout.
2. **Existing approved cloud:** preferred next route if the user already has a suitable account/project and billing authorization.
3. **On-demand rental:** technically practical; L40S is the recommendation. No instance has been created and no account has been accessed.
4. **Notebook GPU:** useful only for initial proof if it actually allocates a 48 GB GPU or a verified 24 GB device that can load the official stack; session persistence and inbound service connectivity are weak.

No provider, budget, account, or GPU allocation is available in the project configuration. The next user decision is whether an existing institutional/approved GPU can be used, or whether to authorize a named rental provider and maximum spend. No resource should be started before that decision.

## Sources

- [Official Patram 1.5 model card and runtime instructions](https://huggingface.co/bharatgenai/Patram1.5-7B)
- [UpCloud GPU server configurations and current prices](https://upcloud.com/global/products/gpu-servers-get-started/)
- [UpCloud GPU server availability](https://upcloud.com/docs/products/gpu-servers/availability/)
- [AWS G5 instance specifications](https://aws.amazon.com/ec2/instance-types/g5/)
- [Google Cloud GPU pricing](https://cloud.google.com/products/compute/gpus-pricing)
