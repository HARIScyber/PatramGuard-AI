"""Verify real BharatGen Patram 1.5 - 7B inference on demo documents.

Prints one of three standardized verdicts:
  - REAL_MODEL_VERIFIED
  - BLOCKED
  - FAILED
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import get_settings
from backend.model.model_loader import inspect_patram_readiness
from backend.model.patram_client import ModelAdapterError, PatramClient
from backend.processing.pdf_processor import extract_image_page, extract_pdf_pages
from backend.schemas.models import ExtractionTask


def main() -> int:
    settings = get_settings()
    readiness = inspect_patram_readiness(settings)
    print(json.dumps(readiness.model_dump(), indent=2))

    if not readiness.inference_configured:
        print("\nSTATUS: BLOCKED")
        print("Real Patram 1.5 - 7B inference is NOT available in this environment.")
        print("See docs/PATRAM_GPU_DEPLOYMENT.md for GPU/vLLM setup instructions.")
        return 2

    client = PatramClient(settings)
    demo_dir = PROJECT_ROOT / "datasets" / "demo"
    out_dir = PROJECT_ROOT / "results" / "real_patram_inference"
    out_dir.mkdir(parents=True, exist_ok=True)
    targets = [
        ("clean_pdf", demo_dir / "clean_invoice.pdf", ExtractionTask.INVOICE),
        ("conflicting_pdf", demo_dir / "conflicting_invoice.pdf", ExtractionTask.INVOICE),
        ("blurred_image", demo_dir / "blurred_receipt_scan.png", ExtractionTask.RECEIPT),
    ]

    summary = []
    for label, path, task in targets:
        if not path.exists():
            continue
        parsed = (
            extract_pdf_pages(path, out_dir / "pages", label)
            if path.suffix.lower() == ".pdf"
            else extract_image_page(path, out_dir / "pages", label)
        )
        img_paths = [p.image_path for p in parsed.pages]
        page_texts = [{"page_number": p.page_number, "text": p.text} for p in parsed.pages]
        try:
            res = client.extract(img_paths, page_texts, task=task)
            res_json = {
                "label": label,
                "request_id": res.get("request_id"),
                "execution_mode": res["execution_mode"],
                "model_name": res["model_name"],
                "model_revision": res.get("model_revision"),
                "latency_ms": res["latency_ms"],
                "raw_response": res["raw_response"],
                "fields": [f.model_dump() for f in res["fields"]],
            }
            (out_dir / f"{label}.json").write_text(json.dumps(res_json, indent=2), encoding="utf-8")
            summary.append({"label": label, "ok": True, "latency_ms": res["latency_ms"], "fields": len(res["fields"])})
        except ModelAdapterError as exc:
            summary.append({"label": label, "ok": False, "error_code": exc.error_code, "error": str(exc)})
            (out_dir / "verification_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
            print("\nSTATUS: FAILED")
            return 1

    if not summary:
        print("\nSTATUS: FAILED — no demo documents were available")
        return 1
    (out_dir / "verification_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("\nSTATUS: REAL_MODEL_VERIFIED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
