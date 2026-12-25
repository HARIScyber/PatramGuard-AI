"""Report Colab OS, disk, RAM, CUDA and GPU suitability without model downloads."""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


def _run(args: list[str]) -> str | None:
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=10, check=True)
        return p.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def collect() -> dict[str, Any]:
    info: dict[str, Any] = {
        "python": sys.version.split()[0],
        "os": platform.platform(),
        "cpu_count": os.cpu_count(),
        "cpu": platform.processor() or platform.machine(),
        "ram_bytes": None,
        "available_ram_bytes": None,
        "free_disk_bytes": shutil.disk_usage(Path.cwd()).free,
        "nvidia_smi": None,
        "torch": None,
        "cuda_available": False,
        "gpu_name": None,
        "gpu_total_vram_bytes": 0,
        "gpu_free_vram_bytes": 0,
    }
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                info["ram_bytes"] = int(line.split()[1]) * 1024
            elif line.startswith("MemAvailable:"):
                info["available_ram_bytes"] = int(line.split()[1]) * 1024
    except OSError:
        pass
    info["nvidia_smi"] = _run(["nvidia-smi", "--query-gpu=name,driver_version,memory.total,memory.free", "--format=csv,noheader,nounits"])
    try:
        import torch
        info["torch"] = torch.__version__
        info["cuda_runtime"] = torch.version.cuda
        info["cuda_available"] = bool(torch.cuda.is_available())
        if info["cuda_available"]:
            idx = torch.cuda.current_device()
            prop = torch.cuda.get_device_properties(idx)
            free, total = torch.cuda.mem_get_info(idx)
            info.update(gpu_name=prop.name, gpu_total_vram_bytes=int(total), gpu_free_vram_bytes=int(free), gpu_bf16_supported=bool(torch.cuda.is_bf16_supported()))
    except Exception as exc:
        info["torch_error"] = type(exc).__name__

    total = info["gpu_total_vram_bytes"]
    free = info["gpu_free_vram_bytes"]
    ram = info["ram_bytes"] or 0
    disk = info["free_disk_bytes"]
    if not info["cuda_available"]:
        status = "GPU_UNAVAILABLE"
    elif total < 24 * 1024**3 or free < 20 * 1024**3 or ram < 24 * 1024**3 or (info["available_ram_bytes"] or 0) < 16 * 1024**3 or disk < 32 * 1024**3:
        status = "GPU_INSUFFICIENT"
    elif total < 40 * 1024**3 or free < 36 * 1024**3:
        status = "GPU_POTENTIALLY_SUITABLE"
    elif ram < 32 * 1024**3 or disk < 32 * 1024**3:
        status = "GPU_POTENTIALLY_SUITABLE"
    else:
        status = "GPU_SUITABLE_FOR_TEST"
    info["status"] = status
    info["model_download_allowed"] = status in {"GPU_POTENTIALLY_SUITABLE", "GPU_SUITABLE_FOR_TEST"}
    info["notes"] = "24–40 GiB is a constrained batch-one test tier; 40+ GiB with adequate free VRAM/RAM/disk is preferred. No weights were downloaded by preflight."
    return info


if __name__ == "__main__":
    print(json.dumps(collect(), indent=2))
