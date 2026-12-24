"""Generate and measure a small synthetic OCR corpus without fake OCR results."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.verification.independent_reader import extract_field_value_from_text
from backend.verification.ocr_reader import OCRResult, read_image_with_ocr


def _edit_distance(left: str, right: str) -> int:
    previous = list(range(len(right) + 1))
    for left_index, left_char in enumerate(left, start=1):
        current = [left_index]
        for right_index, right_char in enumerate(right, start=1):
            current.append(min(
                current[-1] + 1,
                previous[right_index] + 1,
                previous[right_index - 1] + (left_char != right_char),
            ))
        previous = current
    return previous[-1]


def _cer(expected: str, actual: str) -> float:
    return _edit_distance(expected, actual) / max(1, len(expected))


def _wer(expected: str, actual: str) -> float:
    expected_words = expected.split()
    actual_words = actual.split()
    previous = list(range(len(actual_words) + 1))
    for expected_index, expected_word in enumerate(expected_words, start=1):
        current = [expected_index]
        for actual_index, actual_word in enumerate(actual_words, start=1):
            current.append(min(
                current[-1] + 1,
                previous[actual_index] + 1,
                previous[actual_index - 1] + (expected_word != actual_word),
            ))
        previous = current
    return previous[-1] / max(1, len(expected_words))


def _font_path() -> Path | None:
    candidates = [
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/Nirmala.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ]
    return next((path for path in candidates if path.exists()), None)


def _render_case(case: Dict[str, Any], output_dir: Path) -> List[Path]:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    font_path = _font_path()
    if case["category"] == "multilingual_code_mixed" and Path("C:/Windows/Fonts/Nirmala.ttf").exists():
        font_path = Path("C:/Windows/Fonts/Nirmala.ttf")
    font = ImageFont.truetype(str(font_path), 42) if font_path else ImageFont.load_default()
    paths: List[Path] = []
    page_texts = case.get("pages") or [case["text"]]
    for page_index, page_text in enumerate(page_texts, start=1):
        image = Image.new("RGB", (1800, 700), "white")
        draw = ImageDraw.Draw(image)
        y = 80
        for line in page_text.splitlines():
            draw.text((80, y), line, fill="black", font=font)
            y += 70
        category = case["category"]
        if category == "low_resolution":
            image = image.resize((900, 350)).resize((1800, 700))
        elif category == "blurred":
            image = image.filter(ImageFilter.GaussianBlur(radius=2.0))
        elif category == "skewed":
            image = image.rotate(7, expand=True, fillcolor="white")
        elif category == "faint_text":
            faint = Image.new("RGB", image.size, (255, 255, 255))
            faint_draw = ImageDraw.Draw(faint)
            y = 80
            for line in page_text.splitlines():
                faint_draw.text((80, y), line, fill=(170, 170, 170), font=font)
                y += 70
            image = faint
        elif category == "noisy":
            pixels = image.load()
            for x in range(0, image.width, 17):
                for y in range(0, image.height, 19):
                    pixels[x, y] = (120, 120, 120)
        elif category == "table":
            draw = ImageDraw.Draw(image)
            for x in (70, 650, 1050, 1600):
                draw.line((x, 60, x, 360), fill="black", width=2)
            for y in (60, 130, 200, 270, 360):
                draw.line((70, y, 1600, y), fill="black", width=2)
        elif category == "handwritten_style":
            image = image.rotate(-2, expand=True, fillcolor="white")
        path = output_dir / f"{case['id']}_p{page_index}.png"
        image.save(path)
        paths.append(path)
    if case["category"] == "multi_page":
        import pymupdf
        from backend.processing.pdf_processor import extract_pdf_pages

        pdf_path = output_dir / f"{case['id']}.pdf"
        with pymupdf.open() as document:
            for path in paths:
                page = document.new_page(width=864, height=336)
                page.insert_image(page.rect, filename=str(path))
            document.save(pdf_path)
        rendered = extract_pdf_pages(pdf_path, output_dir / "rendered", case["id"])
        if len(rendered.pages) != len(paths) or any(page.text.strip() for page in rendered.pages):
            raise ValueError("Expected a complete image-only PDF fixture")
        return [page.image_path for page in rendered.pages]
    return paths


def _measure_case(case: Dict[str, Any], image_paths: List[Path], engine: str, timeout: int) -> Dict[str, Any]:
    started = time.perf_counter()
    results: List[OCRResult] = [read_image_with_ocr(path, engine, timeout_seconds=timeout) for path in image_paths]
    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    combined_text = "\n".join(result.text for result in results if result.text)
    expected = case["text"]
    errors = [
        result.error_code or ("OCR_UNAVAILABLE" if not result.available else "OCR_FAILURE" if result.error else "NO_OUTPUT")
        for result in results if not result.available or result.error_code or result.error or not result.text.strip()
    ]
    executed = bool(results) and not errors
    lines = [line for result in results for line in result.lines]
    field_results = {}
    for field_name, expected_value in case.get("fields", {}).items():
        actual_value = extract_field_value_from_text(field_name, combined_text)
        field_results[field_name] = {
            "expected": expected_value,
            "actual": actual_value,
            "correct": actual_value == expected_value,
        }
    return {
        "id": case["id"],
        "category": case["category"],
        "status": "EXECUTED" if executed else (errors[0] if errors else "OCR_FAILURE"),
        "pages": len(results),
        "boxes": sum(line.bbox is not None for line in lines),
        "confidence": [line.confidence for line in lines if line.confidence is not None],
        "engine": results[0].engine if results else "none",
        "version": results[0].version if results else "n/a",
        "cer": _cer(expected, combined_text) if executed else None,
        "wer": _wer(expected, combined_text) if executed else None,
        "field_results": field_results,
        "latency_ms": elapsed_ms,
        "peak_memory_mb": None,
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", default="datasets/ocr_benchmark/manifest.json")
    parser.add_argument("--output", default="results/ocr_benchmark.json")
    parser.add_argument("--engine", default="auto")
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args()
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(prefix="patramguard-ocr-benchmark-") as temp_dir:
        artifact_dir = Path(temp_dir)
        cases = []
        for case in manifest["cases"]:
            cases.append(_measure_case(case, _render_case(case, artifact_dir), args.engine, args.timeout))
        invalid = artifact_dir / "invalid.png"
        invalid.write_bytes(b"invalid synthetic file")
        invalid_code = read_image_with_ocr(invalid, args.engine, timeout_seconds=args.timeout).error_code
    executed = [case for case in cases if case["status"] == "EXECUTED"]
    scores = [score for case in executed for score in case["confidence"]]
    summary = {
        "malformed_image": invalid_code,
        "confidence": {
            "count": len(scores), "min": min(scores), "median": statistics.median(scores), "max": max(scores),
        } if scores else None,
        "measured": bool(executed),
        "case_count": len(cases),
        "executed_count": len(executed),
        "failure_rate": round((len(cases) - len(executed)) / max(1, len(cases)), 3),
        "mean_cer": round(sum(case["cer"] for case in executed) / len(executed), 4) if executed else None,
        "mean_wer": round(sum(case["wer"] for case in executed) / len(executed), 4) if executed else None,
        "mean_latency_ms": round(sum(case["latency_ms"] for case in executed) / len(executed), 2) if executed else None,
        "field_accuracy": (
            round(
                sum(item["correct"] for case in executed for item in case["field_results"].values())
                / max(1, sum(len(case["field_results"]) for case in executed)),
                4,
            )
            if executed
            else None
        ),
    }
    result = {"manifest": str(Path(args.manifest)), "engine_requested": args.engine, "summary": summary, "cases": cases}
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0 if executed and len(executed) == len(cases) and invalid_code == "OCR_INVALID_IMAGE" else 2


if __name__ == "__main__":
    raise SystemExit(main())
