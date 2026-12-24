"""Run actual Tesseract OCR and optionally score against a supplied ground truth."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


def _edit_distance(a: list[str], b: list[str]) -> int:
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        nxt = [i]
        for j, y in enumerate(b, 1):
            nxt.append(min(nxt[-1] + 1, row[j] + 1, row[j - 1] + (x != y)))
        row = nxt
    return row[-1]


def _rate(ref: list[str], hyp: list[str]) -> float | None:
    if not ref:
        return None
    return _edit_distance(ref, hyp) / len(ref)


def _ocr_image(path: Path) -> dict[str, Any]:
    import pytesseract
    from PIL import Image

    with Image.open(path) as im:
        image = im.convert("RGB")
    start = time.perf_counter()
    text = pytesseract.image_to_string(image)
    data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
    latency = round((time.perf_counter() - start) * 1000, 2)
    confidences = []
    boxes = []
    for i, raw_conf in enumerate(data.get("conf", [])):
        try:
            conf = float(raw_conf)
        except (TypeError, ValueError):
            continue
        token = (data.get("text", [""])[i] or "").strip()
        if token and conf >= 0:
            confidences.append(conf)
            boxes.append({"text": token, "confidence": conf, "left": data["left"][i], "top": data["top"][i], "width": data["width"][i], "height": data["height"][i]})
    return {"text": text.strip(), "latency_ms": latency, "word_count": len(text.split()), "mean_word_confidence": round(sum(confidences) / len(confidences), 2) if confidences else None, "boxes": boxes}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+", type=Path)
    ap.add_argument("--ground-truth", type=Path, help="JSON object mapping basename to reference transcription.")
    ap.add_argument("--output", type=Path, default=Path("colab/reports/ocr_validation.json"))
    args = ap.parse_args()
    if not shutil.which("tesseract"):
        print(json.dumps({"status": "OCR_ENGINE_UNAVAILABLE", "reason": "tesseract executable is not installed"}))
        return 2
    try:
        import pytesseract
        import pymupdf as fitz
    except Exception as exc:
        print(json.dumps({"status": "OCR_ENGINE_UNAVAILABLE", "reason": type(exc).__name__}))
        return 2
    gt = json.loads(args.ground_truth.read_text(encoding="utf-8")) if args.ground_truth else {}
    results: list[dict[str, Any]] = []
    for source in args.inputs:
        path = source.resolve()
        if not path.is_file():
            results.append({"file": path.name, "status": "INPUT_MISSING"})
            continue
        try:
            if path.suffix.lower() == ".pdf":
                pdf = fitz.open(path)
                if len(pdf) > 20:
                    pdf.close()
                    raise ValueError("PDF page limit is 20 for this validation run")
                pages = []
                for i, page in enumerate(pdf):
                    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                    image_path = Path(f"/tmp/colab_ocr_{path.stem}_{i + 1}.png")
                    pix.save(image_path)
                    page_result = _ocr_image(image_path)
                    image_path.unlink(missing_ok=True)
                    pages.append(page_result)
                text = "\n".join(p["text"] for p in pages)
                latency = round(sum(p["latency_ms"] for p in pages), 2)
                boxes = [{"page": i + 1, **box} for i, p in enumerate(pages) for box in p["boxes"]]
                mean_conf = [p["mean_word_confidence"] for p in pages if p["mean_word_confidence"] is not None]
            else:
                one = _ocr_image(path)
                pages, text, latency, boxes = [one], one["text"], one["latency_ms"], one["boxes"]
                mean_conf = [one["mean_word_confidence"]] if one["mean_word_confidence"] is not None else []
            reference = gt.get(path.name)
            ref_words = re.findall(r"\w+", reference.casefold()) if isinstance(reference, str) else []
            hyp_words = re.findall(r"\w+", text.casefold())
            ref_chars = list(reference.casefold()) if isinstance(reference, str) else []
            hyp_chars = list(text.casefold())
            results.append({"file": path.name, "status": "OCR_SUCCEEDED", "engine": "tesseract", "version": str(pytesseract.get_tesseract_version()), "page_count": len(pages), "page_texts": [p["text"] for p in pages], "latency_ms": latency, "mean_word_confidence": round(sum(mean_conf) / len(mean_conf), 2) if mean_conf else None, "word_error_rate": _rate(ref_words, hyp_words), "character_error_rate": _rate(ref_chars, hyp_chars), "ground_truth_provided": isinstance(reference, str), "text": text, "boxes": boxes})
        except Exception as exc:
            results.append({"file": path.name, "status": "OCR_FAILED", "error_type": type(exc).__name__})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({"status": "COMPLETED", "results": results}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"status": "COMPLETED", "result_count": len(results), "output": str(args.output)}))
    return 0 if results and all(r["status"] == "OCR_SUCCEEDED" for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
