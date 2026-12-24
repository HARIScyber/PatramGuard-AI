# GPU Feasibility Execution Report

Date: 2026-12-24  
Repository: `D:/Project A/PatramGuard-AI`  
Branch: `phase5/ocr-verification-and-ci`  
HEAD: `c852285 feat: complete milestones A through C hardening`

## Repository protection

Git state was inspected before execution. Existing modified and untracked files were preserved. No reset, clean, stash, deletion, commit or push was performed.

## Hardware evidence

| Component | Detected value | Required for genuine Patram | Result |
|---|---|---|---|
| Operating system | Windows 10 build `10.0.26320`, AMD64 | Supported Linux GPU host preferred | Local development only |
| CPU | Intel64 Family 6 Model 140, 2 physical / 4 logical cores | Not the primary constraint | Detected, exact marketing model unavailable |
| System RAM | 7.74 GB total; approximately 0.39 GB free during probe, fluctuating around 1.4–1.6 GB | 32 GB recommended | Insufficient |
| Display adapter | Exact model unavailable through this restricted session | NVIDIA CUDA GPU | Cannot verify; do not guess |
| NVIDIA driver | `nvidia-smi` not installed/found | Working NVIDIA driver | Not detected |
| CUDA toolkit | `nvcc` not installed/found | CUDA runtime and driver | Not detected |
| PyTorch | `2.7.1+cpu`; CUDA build `None` | CUDA-enabled PyTorch | CPU-only |
| CUDA runtime | `torch.cuda.is_available() = False`, device count `0` | At least one CUDA device | Failed |
| Free disk | 871.56 GB on the project drive | Approximately 30–50 GB for deployment | Sufficient for storage only |
| WSL2 | `wsl --status` denied by the environment | Optional Linux deployment path | Not verified |
| Docker | CLI found; daemon was not available in prior validation | Optional container runtime | Not validated as running |

The Windows CIM, PnP and DXDIAG queries were denied or unavailable inside this restricted session. Therefore the exact laptop manufacturer, model and display adapter are intentionally reported as **not verified**, not inferred from shared memory or driver-file names.

## Classification

`CUDA_NOT_AVAILABLE`

The local machine cannot run genuine Patram inference. Do not install CUDA as a workaround, repeatedly download model weights, or force BF16 inference on CPU.

## Execution evidence

```text
python=3.11.7 64-bit
torch=2.7.1+cpu
torch_cuda_build=None
cuda_available=False
cuda_count=0
nvidia-smi=NOT_FOUND
nvcc=NOT_FOUND
```

The Patram smoke test returned `BLOCKED` because there is no CUDA device and the host has insufficient RAM for the approximately 14.45 GiB local model weights plus runtime overhead.

## Decision

Use this laptop for backend development, security tests and report generation only. Use an authorized Linux GPU host or trusted internal endpoint for genuine OCR/model validation. The exact local GPU model can be supplied later with `nvidia-smi` or Windows Task Manager if a non-restricted hardware session is available.
