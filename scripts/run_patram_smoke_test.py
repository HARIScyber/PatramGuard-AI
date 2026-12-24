"""Run one genuine Patram image inference when the host is actually ready.

This script never substitutes a mock result. It exits with status 2 when
hardware, authentication, model access or the input image is unavailable.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import Settings
from backend.model.model_loader import inspect_patram_readiness


def _move_inputs(inputs, device):
    if hasattr(inputs, "to"):
        return inputs.to(device)
    return {key: value.to(device) if hasattr(value, "to") else value for key, value in inputs.items()}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", default="datasets/demo/blurred_receipt_scan.png")
    parser.add_argument("--question", default="Extract the visible document text as JSON with field names and evidence.")
    parser.add_argument("--model-id", default=None)
    args = parser.parse_args()

    settings = Settings(patram_mode="transformers")
    model_id = args.model_id or settings.patram_model_id
    image_path = Path(args.image).resolve()
    readiness = inspect_patram_readiness(settings)
    blockers = list(readiness.blocker_reasons)
    if not image_path.is_file():
        blockers.append(f"Input image does not exist: {image_path}")
    if blockers:
        print(json.dumps({
            "status": "BLOCKED",
            "model_id": model_id,
            "image": str(image_path),
            "hardware": readiness.model_dump(),
            "blockers": blockers,
        }, indent=2))
        return 2

    try:
        import torch  # type: ignore
        from PIL import Image
        from transformers import AutoModelForImageTextToText, AutoProcessor  # type: ignore

        token = settings.effective_hf_token or None
        started = time.perf_counter()
        processor = AutoProcessor.from_pretrained(
            model_id,
            revision=settings.patram_model_revision,
            trust_remote_code=settings.patram_trust_remote_code,
            token=token,
        )
        model = AutoModelForImageTextToText.from_pretrained(
            model_id,
            revision=settings.patram_model_revision,
            trust_remote_code=settings.patram_trust_remote_code,
            torch_dtype=torch.bfloat16,
            device_map="auto",
            token=token,
        ).eval()
        with Image.open(image_path) as image:
            messages = [{
                "role": "user",
                "content": [
                    {"type": "image", "url": str(image_path)},
                    {"type": "text", "text": args.question},
                ],
            }]
            inputs = processor.apply_chat_template(
                messages,
                add_generation_prompt=True,
                tokenize=True,
                return_dict=True,
                return_tensors="pt",
            )
            inputs = _move_inputs(inputs, model.device)
            with torch.no_grad():
                output_ids = model.generate(
                    **inputs,
                    max_new_tokens=settings.patram_max_new_tokens,
                    do_sample=False,
                )
            prompt_length = inputs["input_ids"].shape[1]
            response = processor.batch_decode(
                output_ids[:, prompt_length:], skip_special_tokens=True
            )[0]
        print(json.dumps({
            "status": "SUCCESS",
            "model_id": model_id,
            "revision": settings.patram_model_revision,
            "image": str(image_path),
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            "device": str(model.device),
            "response": response,
        }, indent=2, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({
            "status": "FAILED",
            "model_id": model_id,
            "error_type": type(exc).__name__,
            "error": str(exc).splitlines()[0][:500],
        }, indent=2))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
