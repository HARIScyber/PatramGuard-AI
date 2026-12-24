"""Run one genuine Patram 1.5 image inference and write a redacted report.

This script never substitutes a mock. It exits non-zero unless CUDA, the official
model/processor, and a non-empty structured response from real generation succeed.
Set HF_TOKEN in the secure environment on the authorized GPU host; it is never
printed or written to the report.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
MODEL_ID = "bharatgenai/Patram1.5-7B"
MIN_FREE_DISK_BYTES = 32 * 1024**3
VALID_STATES = {
    "GPU_UNAVAILABLE",
    "MODEL_ACCESS_BLOCKED",
    "MODEL_DOWNLOAD_FAILED",
    "RUNTIME_INCOMPATIBLE",
    "MODEL_LOAD_FAILED",
    "INFERENCE_FAILED",
    "INFERENCE_SUCCEEDED",
}


def _gpu_snapshot(torch: Any) -> dict[str, Any]:
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is not available to PyTorch.")
    device_index = torch.cuda.current_device()
    props = torch.cuda.get_device_properties(device_index)
    snapshot: dict[str, Any] = {
        "name": torch.cuda.get_device_name(device_index),
        "index": device_index,
        "total_vram_bytes": int(props.total_memory),
        "free_vram_bytes": int(torch.cuda.mem_get_info(device_index)[0]),
        "bf16_supported": bool(torch.cuda.is_bf16_supported(including_emulation=False)),
    }
    try:
        completed = subprocess.run(
            ["nvidia-smi", "--query-gpu=driver_version,memory.total,memory.used", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
        row = completed.stdout.strip().splitlines()[device_index].split(",")
        snapshot["driver_version"] = row[0].strip()
        snapshot["nvidia_smi_total_vram_mib"] = int(row[1].strip())
        snapshot["nvidia_smi_used_vram_mib_before_load"] = int(row[2].strip())
    except (OSError, subprocess.SubprocessError, IndexError, ValueError):
        snapshot["nvidia_smi_probe"] = "unavailable"
    return snapshot


def _write_report(path: Path, report: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--image",
        type=Path,
        default=PROJECT_ROOT / "datasets" / "demo" / "blurred_receipt_scan.png",
        help="Image to submit to the genuine model (default: local blurred receipt demo).",
    )
    parser.add_argument("--revision", default=os.environ.get("PATRAM_MODEL_REVISION", "main"))
    parser.add_argument(
        "--report",
        type=Path,
        default=PROJECT_ROOT / "reports" / "real_patram_inference_redacted.json",
    )
    args = parser.parse_args()

    image_path = args.image.expanduser().resolve()
    report_path = args.report.expanduser().resolve()
    report: dict[str, Any] = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "GPU_UNAVAILABLE",
        "model_id": MODEL_ID,
        "requested_revision": args.revision,
        "image_name": image_path.name,
        "real_inference": False,
        "secrets_included": False,
    }

    try:
        import torch
    except Exception as exc:
        report["reason"] = f"PyTorch import failed: {type(exc).__name__}."
        _write_report(report_path, report)
        print(json.dumps({"status": report["status"], "report": str(report_path)}))
        return 2

    try:
        gpu = _gpu_snapshot(torch)
    except Exception as exc:
        report["reason"] = str(exc)
        report["torch_version"] = getattr(torch, "__version__", "unknown")
        _write_report(report_path, report)
        print(json.dumps({"status": report["status"], "report": str(report_path)}))
        return 2

    report["gpu"] = gpu
    report["torch_version"] = torch.__version__
    report["cuda_runtime_version"] = torch.version.cuda
    if not gpu["bf16_supported"] or gpu["free_vram_bytes"] < 20 * 1024**3:
        report["reason"] = "Native BF16 and 20 GiB free VRAM are required; download skipped."
        _write_report(report_path, report)
        print(json.dumps({"status": report["status"], "report": str(report_path)}))
        return 2
    report["status"] = "MODEL_DOWNLOAD_FAILED"
    if not image_path.is_file() or image_path.stat().st_size == 0:
        report["status"] = "INFERENCE_FAILED"
        report["reason"] = "Input image is missing or empty."
        _write_report(report_path, report)
        print(json.dumps({"status": report["status"], "report": str(report_path)}))
        return 7

    cache_root = Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface")).expanduser()
    cache_root.mkdir(parents=True, exist_ok=True)
    free_bytes = shutil.disk_usage(cache_root).free
    report["available_cache_disk_bytes_before_download"] = free_bytes
    if free_bytes < MIN_FREE_DISK_BYTES:
        report["reason"] = "Less than 32 GiB free on the Hugging Face cache volume; download skipped."
        _write_report(report_path, report)
        print(json.dumps({"status": report["status"], "report": str(report_path)}))
        return 3

    try:
        from PIL import Image
        from huggingface_hub import HfApi
        from backend.model.inference import parse_patram_json_response_strict
        from transformers import AutoModelForImageTextToText, AutoProcessor
    except Exception as exc:
        report["status"] = "RUNTIME_INCOMPATIBLE"
        report["reason"] = f"Official Transformers/Pillow imports failed: {type(exc).__name__}."
        _write_report(report_path, report)
        print(json.dumps({"status": report["status"], "report": str(report_path)}))
        return 4

    token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN")
    if not token:
        report["status"] = "MODEL_ACCESS_BLOCKED"
        report["reason"] = "No Hugging Face token is available in the secure process environment."
        _write_report(report_path, report)
        print(json.dumps({"status": report["status"], "report": str(report_path)}))
        return 3

    model = None
    try:
        info = HfApi(token=token).model_info(MODEL_ID, revision=args.revision)
        if info.id != MODEL_ID or not info.sha:
            raise ValueError("Model identity could not be confirmed.")
        report["resolved_model_revision"] = info.sha
        started = time.perf_counter()
        processor = AutoProcessor.from_pretrained(
            MODEL_ID, revision=info.sha, trust_remote_code=True, token=token
        )
    except Exception as exc:
        report["status"] = "MODEL_ACCESS_BLOCKED" if "401" in str(exc) or "403" in str(exc) else "MODEL_DOWNLOAD_FAILED"
        report["reason"] = f"Processor download/initialization failed: {type(exc).__name__}."
        _write_report(report_path, report)
        print(json.dumps({"status": report["status"], "report": str(report_path)}))
        return 3

    try:
        report["processor_initialization_ms"] = round((time.perf_counter() - started) * 1000, 2)
        started = time.perf_counter()
        model = AutoModelForImageTextToText.from_pretrained(
            MODEL_ID,
            revision=info.sha,
            trust_remote_code=True,
            token=token,
            torch_dtype=torch.bfloat16,
            device_map={"": f"cuda:{gpu['index']}"},
        ).eval()
        if getattr(model.config, "_commit_hash", None) != info.sha or model.device.type != "cuda":
            raise ValueError("Model revision or device mismatch")
    except Exception as exc:
        report["status"] = "MODEL_LOAD_FAILED"
        report["reason"] = f"Official model load failed: {type(exc).__name__}."
        report["model_initialization_ms"] = round((time.perf_counter() - started) * 1000, 2)
        _write_report(report_path, report)
        print(json.dumps({"status": report["status"], "report": str(report_path)}))
        return 5
    finally:
        # Keep the token only in process memory for the Hub request; never serialize it.
        token = None

    report["model_initialization_ms"] = round((time.perf_counter() - started) * 1000, 2)
    model_revision = getattr(getattr(model, "config", None), "_commit_hash", None)
    report["resolved_model_revision"] = model_revision
    report["model_class"] = type(model).__name__
    report["processor_class"] = type(processor).__name__
    report["status"] = "INFERENCE_FAILED"
    try:
        with Image.open(image_path) as opened:
            image = opened.convert("RGB")
        messages = [{
            "role": "user",
            "content": [
                {"type": "image", "image": image},
                {"type": "text", "text": (
                    "Read this document image and return only a JSON object with a top-level "
                    "fields array. Each item should include field_name, value, and evidence_text. "
                    "Do not invent unreadable values."
                )},
            ],
        }]
        inputs = processor.apply_chat_template(
            messages,
            add_generation_prompt=True,
            tokenize=True,
            return_dict=True,
            return_tensors="pt",
        )
        inputs = inputs.to(f"cuda:{gpu['index']}")
        if "pixel_values" not in inputs or not inputs["pixel_values"].is_cuda:
            raise ValueError("Image tensor not available on GPU")
        torch.cuda.reset_peak_memory_stats(gpu["index"])
        torch.cuda.synchronize(gpu["index"])
        inference_started = time.perf_counter()
        with torch.inference_mode():
            generated = model.generate(**inputs, max_new_tokens=512, do_sample=False)
        torch.cuda.synchronize(gpu["index"])
        latency_ms = round((time.perf_counter() - inference_started) * 1000, 2)
        input_tokens = int(inputs["input_ids"].shape[-1])
        response_tokens = generated[0][input_tokens:]
        response_text = processor.decode(response_tokens, skip_special_tokens=True).strip()
        response_bytes = response_text.encode("utf-8")
        fields = []
        try:
            fields = parse_patram_json_response_strict(response_text)
        except ValueError:
            pass
        structured_valid = bool(fields) and generated.is_cuda and torch.cuda.max_memory_allocated(gpu["index"]) > 0
        report.update({
            "status": "INFERENCE_SUCCEEDED" if structured_valid else "INFERENCE_FAILED",
            "real_inference": structured_valid,
            "inference_latency_ms": latency_ms,
            "input_tokens": input_tokens,
            "generated_tokens": int(response_tokens.shape[-1]),
            "response_sha256": hashlib.sha256(response_bytes).hexdigest(),
            "response_characters": len(response_text),
            "structured_response_valid": structured_valid,
            "field_count": len(fields) if structured_valid else None,
            "peak_gpu_memory_bytes": int(torch.cuda.max_memory_allocated(gpu["index"])),
            "gpu_memory_reserved_bytes": int(torch.cuda.max_memory_reserved(gpu["index"])),
            "raw_response_saved": False,
        })
        if not structured_valid:
            report["reason"] = "Real generation completed, but output was not valid JSON with a fields array."
    except Exception as exc:
        report["status"] = "INFERENCE_FAILED"
        report["real_inference"] = False
        report["reason"] = f"Image inference failed: {type(exc).__name__}."

    _write_report(report_path, report)
    print(json.dumps({"status": report["status"], "report": str(report_path)}))
    return 0 if report["status"] == "INFERENCE_SUCCEEDED" else 6


if __name__ == "__main__":
    sys.exit(main())
