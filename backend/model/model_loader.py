"""Hardware, memory, dependency, and Hugging Face readiness checks for Patram 1.5 - 7B."""

from __future__ import annotations

import ctypes
import importlib.util
import os
import platform
import shutil
from pathlib import Path
from dataclasses import dataclass
from typing import List, Optional, Tuple

from backend.config import Settings
from backend.schemas.models import ModelHardwareReport

PATRAM_MODEL_WEIGHTS_GIB = 14.45  # Measured via HF API: 15,521,657,680 bytes across 3 shards
MIN_RECOMMENDED_RAM_GB = 16.0
MIN_RECOMMENDED_VRAM_GB = 24.0


@dataclass
class MemoryInfo:
    total_gb: float
    available_gb: float


def get_system_memory_gb() -> MemoryInfo:
    """Read real OS RAM figures without requiring psutil."""
    try:
        if platform.system() == "Windows":
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
            return MemoryInfo(
                total_gb=round(stat.ullTotalPhys / (1024**3), 2),
                available_gb=round(stat.ullAvailPhys / (1024**3), 2),
            )
        else:
            page_size = os.sysconf("SC_PAGE_SIZE")
            phys_pages = os.sysconf("SC_PHYS_PAGES")
            avail_pages = os.sysconf("SC_AVPHYS_PAGES")
            return MemoryInfo(
                total_gb=round((page_size * phys_pages) / (1024**3), 2),
                available_gb=round((page_size * avail_pages) / (1024**3), 2),
            )
    except Exception:
        return MemoryInfo(total_gb=0.0, available_gb=0.0)


def _check_cuda() -> Tuple[bool, Optional[str], Optional[float]]:
    if importlib.util.find_spec("torch") is None:
        return False, None, None
    try:
        import torch  # type: ignore

        if not torch.cuda.is_available():
            return False, None, None
        props = torch.cuda.get_device_properties(0)
        return True, props.name, round(props.total_memory / (1024**3), 2)
    except Exception:
        return False, None, None


def inspect_patram_readiness(settings: Settings) -> ModelHardwareReport:
    """Inspect real local hardware, dependencies, and auth to choose an honest mode."""
    mem = get_system_memory_gb()
    torch_installed = importlib.util.find_spec("torch") is not None
    transformers_installed = importlib.util.find_spec("transformers") is not None
    cuda_available, gpu_name, vram_gb = _check_cuda()
    hf_token_configured = bool(settings.effective_hf_token)

    blockers: List[str] = []
    if not cuda_available:
        blockers.append("No CUDA GPU detected locally.")
    elif vram_gb is not None and vram_gb < MIN_RECOMMENDED_VRAM_GB:
        blockers.append(
            f"GPU VRAM ({vram_gb:.2f} GB) is below recommended {MIN_RECOMMENDED_VRAM_GB:.0f} GB for bf16 Patram 1.5 - 7B."
        )

    if mem.total_gb < MIN_RECOMMENDED_RAM_GB:
        blockers.append(
            f"System RAM ({mem.total_gb:.2f} GB total, {mem.available_gb:.2f} GB free) is below "
            f"{MIN_RECOMMENDED_RAM_GB:.0f} GB needed for Patram 1.5 - 7B ({PATRAM_MODEL_WEIGHTS_GIB} GiB safetensors)."
        )

    if not torch_installed or not transformers_installed:
        missing = []
        if not torch_installed:
            missing.append("torch")
        if not transformers_installed:
            missing.append("transformers")
        blockers.append(f"Missing Python packages for local inference: {', '.join(missing)}.")

    if not hf_token_configured:
        blockers.append(
            "HF_TOKEN is not configured; bharatgenai/Patram1.5-7B is gated=auto on Hugging Face."
        )

    if cuda_available:
        try:
            import torch
            if not torch.cuda.is_bf16_supported() or torch.cuda.mem_get_info(0)[0] < 20 * 1024**3:
                blockers.append("BF16 capability and 20 GiB free VRAM required by the local test policy.")
        except (ImportError, RuntimeError, AttributeError):
            blockers.append("Could not verify BF16 and free VRAM.")
        cache = Path(os.getenv("HF_HUB_CACHE") or os.getenv("HF_HOME") or Path.home())
        while not cache.exists() and cache != cache.parent:
            cache = cache.parent
        if not cache.exists() or shutil.disk_usage(cache).free < 32 * 1024**3:
            blockers.append("The model cache requires 32 GiB free disk for validation.")
        if mem.available_gb < 16:
            blockers.append("Local test policy requires 16 GiB available RAM.")

    can_run_local = (
        cuda_available
        and (vram_gb or 0.0) >= MIN_RECOMMENDED_VRAM_GB
        and torch_installed
        and transformers_installed
        and hf_token_configured
        and not blockers
    )

    requested = settings.patram_mode.lower().strip()
    if requested == "vllm_endpoint":
        active_mode = "real_patram_vllm"
        real_patram = bool(settings.patram_endpoint_url)
        if not settings.patram_endpoint_url:
            blockers.append("PATRAM_ENDPOINT_URL is empty for explicit vllm_endpoint mode (no silent fallback).")
    elif requested == "transformers":
        active_mode = "real_patram_transformers"
        real_patram = can_run_local
        if not can_run_local:
            blockers.append("Explicit transformers mode requested but hardware/auth checks failed (no silent fallback).")
    elif requested == "mock_test_only":
        active_mode = "mock_test_only"
        real_patram = False
    elif requested == "heuristic_test_only":
        active_mode = "heuristic_test_only"
        real_patram = False
    else:  # auto: selects real when available, else explicitly labelled heuristic_test_only
        if settings.patram_endpoint_url:
            active_mode = "real_patram_vllm"
            real_patram = True
        elif can_run_local:
            active_mode = "real_patram_transformers"
            real_patram = True
        else:
            active_mode = "heuristic_test_only"
            real_patram = False

    return ModelHardwareReport(
        cuda_available=cuda_available,
        gpu_name=gpu_name,
        vram_total_gb=vram_gb,
        ram_total_gb=mem.total_gb,
        ram_available_gb=mem.available_gb,
        hf_token_configured=hf_token_configured,
        transformers_installed=transformers_installed,
        torch_installed=torch_installed,
        estimated_model_size_gb=PATRAM_MODEL_WEIGHTS_GIB,
        can_run_local_bf16=can_run_local,
        active_mode=active_mode,
        real_patram_inference=real_patram,
        blocker_reasons=blockers,
    )
