# Local GPU Setup Guide

## Applicability

This guide is an evidence-based preflight guide. It is **not executable on the current laptop**, which has no detected CUDA runtime and only 7.74 GB RAM. No CUDA or model weights were installed during this sprint.

## Windows preflight

Run these commands in an authorized administrator terminal:

```powershell
nvidia-smi
python -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available(), torch.cuda.device_count())"
```

Proceed only when `nvidia-smi` shows a real NVIDIA device and PyTorch reports a CUDA device. Shared memory shown by Windows is not dedicated VRAM.

## Isolated GPU environment

Use a new environment on a supported GPU host; do not replace the project environment blindly:

```powershell
py -3.11 -m venv .venv-patram-gpu
.\.venv-patram-gpu\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install torch==2.10.0 torchvision transformers==4.57.6 accelerate einops pillow huggingface_hub
```

The versions above follow the official model-card environment. Confirm the correct CUDA wheel index for the installed NVIDIA driver before installing PyTorch; do not guess a CUDA wheel.

## Safe model preflight

```powershell
hf auth login
hf auth whoami
python -c "import torch; assert torch.cuda.is_available(); print(torch.cuda.get_device_name(0)); print(torch.cuda.get_device_properties(0).total_memory)"
```

Only after the preflight succeeds should the authorized operator load `bharatgenai/Patram1.5-7B` with `trust_remote_code=True` and record the exact revision, peak VRAM, latency and response. Never place the token in source, reports or chat.

## Current decision

The local laptop remains classified `CUDA_NOT_AVAILABLE`; this setup is documentation for a different compatible machine, not a claim that local inference is ready.
