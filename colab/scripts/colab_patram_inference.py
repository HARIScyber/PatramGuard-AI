"""Genuine Patram image inference via the official Transformers model class."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MODEL_ID = "bharatgenai/Patram1.5-7B"
STATUSES = {"GPU_UNAVAILABLE", "MODEL_ACCESS_BLOCKED", "MODEL_DOWNLOAD_FAILED", "RUNTIME_INCOMPATIBLE", "MODEL_LOAD_FAILED", "INFERENCE_FAILED", "INFERENCE_SUCCEEDED"}


def _save(path: Path, obj: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("image", type=Path)
    ap.add_argument("--revision", default=os.environ.get("PATRAM_MODEL_REVISION", "main"))
    ap.add_argument("--output", type=Path, default=Path("colab/reports/patram_inference.json"))
    ap.add_argument("--private-raw-output", type=Path, help="Optional Colab-runtime-only output; never include in result exports.")
    ap.add_argument("--max-new-tokens", type=int, default=512)
    args = ap.parse_args()
    report: dict[str, Any] = {"created_at_utc": datetime.now(timezone.utc).isoformat(), "status": "GPU_UNAVAILABLE", "model_id": MODEL_ID, "requested_revision": args.revision, "image_name": args.image.name, "real_inference": False, "raw_response_saved": False}
    try:
        import torch
        if not torch.cuda.is_available():
            raise RuntimeError("PyTorch reports CUDA unavailable")
        gpu_index = torch.cuda.current_device()
        gpu = torch.cuda.get_device_properties(gpu_index)
        free_vram, total_vram = torch.cuda.mem_get_info(gpu_index)
        report.update(gpu_name=gpu.name, total_vram_bytes=int(total_vram), free_vram_bytes=int(free_vram), cuda_runtime=torch.version.cuda, torch_version=torch.__version__)
    except Exception as exc:
        report["reason"] = f"GPU unavailable: {type(exc).__name__}"
        _save(args.output, report)
        print(json.dumps({"status": report["status"], "output": str(args.output)}))
        return 2
    report["status"] = "MODEL_DOWNLOAD_FAILED"
    if int(report["total_vram_bytes"]) < 24 * 1024**3 or int(report["free_vram_bytes"]) < 20 * 1024**3:
        report["status"] = "GPU_INSUFFICIENT"
        report["reason"] = "GPU has under 24 GiB total or 20 GiB free VRAM; model download/load skipped."
        _save(args.output, report)
        print(json.dumps({"status": report["status"], "output": str(args.output)}))
        return 3
    cache_root = Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface")).expanduser()
    cache_root.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(cache_root).free < 32 * 1024**3:
        report["reason"] = "Less than 32 GiB free on model cache volume; download skipped."
        _save(args.output, report)
        print(json.dumps({"status": report["status"], "output": str(args.output)}))
        return 3
    try:
        with open("/proc/meminfo", encoding="ascii") as meminfo:
            memory = {line.split(":", 1)[0]: int(line.split()[1]) * 1024 for line in meminfo if ":" in line and line.split()[1].isdigit()}
        if memory.get("MemTotal", 0) < 24 * 1024**3 or memory.get("MemAvailable", 0) < 16 * 1024**3:
            report.update(status="GPU_INSUFFICIENT", reason="RAM below 24 GiB total or 16 GiB available; model download/load skipped.")
            _save(args.output, report)
            print(json.dumps({"status": report["status"], "output": str(args.output)}))
            return 3
    except OSError:
        report.update(status="RUNTIME_INCOMPATIBLE", reason="Could not verify RAM before model access; model download/load skipped.")
        _save(args.output, report)
        return 3
    token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN")
    if not token:
        report["status"] = "MODEL_ACCESS_BLOCKED"
        report["reason"] = "No Hugging Face token in process environment."
        _save(args.output, report)
        print(json.dumps({"status": report["status"], "output": str(args.output)}))
        return 3
    image_path = args.image.resolve()
    if not image_path.is_file():
        report["status"] = "INFERENCE_FAILED"
        report["reason"] = "Input image is missing."
        _save(args.output, report)
        return 7
    try:
        from huggingface_hub import HfApi
        model_info = HfApi().model_info(MODEL_ID, revision=args.revision, token=token)
        args.revision = model_info.sha
        report["resolved_revision"] = model_info.sha
        report["status"] = "RUNTIME_INCOMPATIBLE"
        from PIL import Image
        from transformers import AutoModelForImageTextToText, AutoProcessor
    except Exception as exc:
        message = str(exc)
        report["status"] = "MODEL_ACCESS_BLOCKED" if any(code in message for code in ("401", "403", "gated")) else "RUNTIME_INCOMPATIBLE"
        report["reason"] = f"Repository access or runtime dependency check failed: {type(exc).__name__}."
        _save(args.output, report)
        return 3
    try:
        start = time.perf_counter()
        processor = AutoProcessor.from_pretrained(MODEL_ID, revision=args.revision, trust_remote_code=True, token=token)
        model = AutoModelForImageTextToText.from_pretrained(MODEL_ID, revision=args.revision, trust_remote_code=True, torch_dtype=torch.bfloat16, device_map=f"cuda:{gpu_index}", token=token).eval()
        report["model_load_ms"] = round((time.perf_counter() - start) * 1000, 2)
        report["model_class"] = type(model).__name__
        report["processor_class"] = type(processor).__name__
        report["resolved_revision"] = getattr(model.config, "_commit_hash", None)
    except Exception as exc:
        report["status"] = "MODEL_LOAD_FAILED"
        report["reason"] = f"Model/processor load failed: {type(exc).__name__}."
        _save(args.output, report)
        return 5
    finally:
        token = None
    try:
        with Image.open(image_path) as opened:
            image = opened.convert("RGB")
        messages = [{"role": "user", "content": [{"type": "image", "image": image}, {"type": "text", "text": "Read this document. Return only a JSON object with a top-level fields array. Each field must contain field_name, value, and evidence. Do not invent unreadable values; abstain when evidence is insufficient."}]}]
        inputs = processor.apply_chat_template(messages, add_generation_prompt=True, tokenize=True, return_dict=True, return_tensors="pt").to(f"cuda:{gpu_index}")
        torch.cuda.reset_peak_memory_stats(gpu_index)
        torch.cuda.synchronize(gpu_index)
        start = time.perf_counter()
        with torch.inference_mode():
            generated = model.generate(**inputs, max_new_tokens=args.max_new_tokens, do_sample=False)
        torch.cuda.synchronize(gpu_index)
        text = processor.decode(generated[0][inputs["input_ids"].shape[-1]:], skip_special_tokens=True).strip()
        clean_text = text
        if clean_text.startswith("```"):
            clean_text = clean_text.split("\n", 1)[1].rsplit("```", 1)[0].strip()
        output: Any = json.loads(clean_text)
        if not isinstance(output, dict) or not isinstance(output.get("fields"), list):
            raise ValueError("Output must be a JSON object with a fields array")
        for field in output["fields"]:
            if not isinstance(field, dict) or not {"field_name", "value", "evidence"}.issubset(field):
                raise ValueError("Each field must contain field_name, value, evidence")
        if args.private_raw_output:
            args.private_raw_output.parent.mkdir(parents=True, exist_ok=True)
            private_payload = {"model_id": MODEL_ID, "resolved_revision": report.get("resolved_revision"), "fields": output["fields"]}
            args.private_raw_output.write_text(json.dumps(private_payload, indent=2, ensure_ascii=False), encoding="utf-8")
            args.private_raw_output.chmod(0o600)
            report["private_raw_output_written"] = True
            report["private_raw_output_name"] = args.private_raw_output.name
        report.update(status="INFERENCE_SUCCEEDED", real_inference=True, inference_latency_ms=round((time.perf_counter() - start) * 1000, 2), peak_gpu_memory_bytes=int(torch.cuda.max_memory_allocated(gpu_index)), reserved_gpu_memory_bytes=int(torch.cuda.max_memory_reserved(gpu_index)), field_count=len(output["fields"]), response_sha256=hashlib.sha256(text.encode()).hexdigest(), response_characters=len(text), structured_response_valid=True, raw_response_saved=False)
        # Keep field text out of the default report to avoid writing document PII.
        report["fields_redacted"] = [{"field_name": f.get("field_name"), "value_present": f.get("value") not in (None, ""), "evidence_present": f.get("evidence") not in (None, "")} for f in output["fields"]]
    except Exception as exc:
        report.update(status="INFERENCE_FAILED", real_inference=False, reason=f"Generation or structured response validation failed: {type(exc).__name__}.")
    _save(args.output, report)
    print(json.dumps({"status": report["status"], "output": str(args.output)}))
    return 0 if report["status"] == "INFERENCE_SUCCEEDED" else 6


if __name__ == "__main__":
    sys.exit(main())
