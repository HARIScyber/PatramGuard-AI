"""Independent OCR with a terminable worker boundary and structured output."""

from __future__ import annotations

import importlib.metadata as md
import json
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple


@dataclass
class OCRStatus:
    available: bool
    engine: str
    version: str
    reason: str = ""


@dataclass
class OCRLine:
    text: str
    confidence: Optional[float] = None
    bbox: Optional[Tuple[float, float, float, float]] = None


@dataclass
class OCRResult:
    text: str
    engine: str
    version: str
    available: bool
    error: Optional[str] = None
    error_code: Optional[str] = None
    lines: List[OCRLine] = field(default_factory=list)

    transform: Dict[str, float] = field(default_factory=dict)

    def page_record(self, number: int) -> dict:
        status = self.error_code or ("EXECUTED" if self.text.strip() else "NO_OUTPUT")
        return {**self.to_dict(), "page_number": number, "status": status}

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "OCRResult":
        lines = []
        for item in data.get("lines", []) or []:
            if not isinstance(item, dict) or not isinstance(item.get("text"), str):
                continue
            bbox = item.get("bbox")
            if isinstance(bbox, list):
                bbox = tuple(float(v) for v in bbox)
            lines.append(
                OCRLine(
                    text=item["text"],
                    confidence=(float(item["confidence"]) if item.get("confidence") is not None else None),
                    bbox=bbox,
                )
            )
        return cls(
            text=str(data.get("text", "")),
            engine=str(data.get("engine", "none")),
            version=str(data.get("version", "n/a")),
            available=bool(data.get("available", False)),
            error=data.get("error"),
            error_code=data.get("error_code"),
            lines=lines,
            transform=data.get("transform", {}),
        )


def _pkg_version(name: str) -> Optional[str]:
    try:
        return md.version(name)
    except md.PackageNotFoundError:
        return None


def _tesseract_command(command: Optional[str] = None) -> str:
    return command or "tesseract"


def detect_ocr_engine(preferred: str = "auto", tesseract_command: Optional[str] = None) -> OCRStatus:
    """Detect Tesseract first, then the practical CPU fallback RapidOCR."""
    pref = (preferred or "auto").strip().lower()
    if pref == "none":
        return OCRStatus(available=False, engine="none", version="n/a", reason="External OCR disabled by configuration (OCR_ENGINE=none).")

    def _check_paddle() -> Optional[OCRStatus]:
        version = _pkg_version("paddleocr")
        return OCRStatus(available=True, engine="paddleocr", version=version or "unknown") if version else None

    def _check_rapid() -> Optional[OCRStatus]:
        version = _pkg_version("rapidocr-onnxruntime")
        return OCRStatus(available=True, engine="rapidocr_onnxruntime", version=version or "unknown") if version else None

    def _check_tess() -> Optional[OCRStatus]:
        version = _pkg_version("pytesseract")
        if version and shutil.which(_tesseract_command(tesseract_command)):
            return OCRStatus(available=True, engine="tesseract", version=version)
        return None

    checks = {
        "tesseract": _check_tess,
        "rapidocr_onnxruntime": _check_rapid,
        "paddleocr": _check_paddle,
    }
    if pref in checks:
        hit = checks[pref]()
        if hit:
            return hit
        return OCRStatus(
            available=False,
            engine=pref,
            version="n/a",
            reason=f"Requested OCR engine '{pref}' is not installed locally or its runtime is not available.",
        )

    for engine in ("tesseract", "rapidocr_onnxruntime", "paddleocr"):
        hit = checks[engine]()
        if hit:
            return hit

    return OCRStatus(
        available=False,
        engine="none",
        version="n/a",
        reason=(
            "No independent OCR engine installed locally "
            "(checked pytesseract+tesseract CLI, rapidocr-onnxruntime and paddleocr)."
        ),
    )


def _validate_image(image_path: Path, max_bytes: int, max_pixels: int) -> Optional[OCRResult]:
    if not image_path.exists() or not image_path.is_file():
        return OCRResult("", "unknown", "n/a", True, f"Image file not found: {image_path}", "OCR_INVALID_IMAGE")
    if image_path.stat().st_size <= 0 or image_path.stat().st_size > max_bytes:
        return OCRResult("", "unknown", "n/a", True, "OCR input is empty or exceeds the configured byte limit.", "OCR_RESOURCE_LIMIT")
    try:
        from PIL import Image

        with Image.open(image_path) as image:
            width, height = image.size
            if width <= 0 or height <= 0 or width * height > max_pixels:
                return OCRResult("", "unknown", "n/a", True, "OCR input exceeds the configured decoded-pixel limit.", "OCR_RESOURCE_LIMIT")
    except Exception as exc:
        return OCRResult("", "unknown", "n/a", True, f"OCR image could not be decoded: {type(exc).__name__}", "OCR_INVALID_IMAGE")
    return None


def _confidence(value: Any) -> Optional[float]:
    try:
        parsed = float(value)
        return None if parsed < 0 else min(1.0, parsed / 100.0 if parsed > 1 else parsed)
    except (TypeError, ValueError):
        return None


def _flatten_box(box: Any) -> Optional[Tuple[float, float, float, float]]:
    if not isinstance(box, list) or len(box) != 4 or not all(isinstance(point, list) and len(point) >= 2 for point in box):
        return None
    xs = [float(point[0]) for point in box]
    ys = [float(point[1]) for point in box]
    return min(xs), min(ys), max(xs), max(ys)


def _run_ocr_engine(
    image_path: Path,
    status: OCRStatus,
    timeout_seconds: int,
    tesseract_command: Optional[str] = None,
    validate_input: bool = True,
) -> OCRResult:
    """Execute one engine. Called in a worker process for production OCR."""
    if validate_input:
        invalid = _validate_image(image_path, max_bytes=25 * 1024 * 1024, max_pixels=50_000_000)
        if invalid:
            invalid.engine = status.engine
            invalid.version = status.version
            return invalid

    try:
        if status.engine == "tesseract":
            import pytesseract  # type: ignore
            from PIL import Image

            if tesseract_command:
                pytesseract.pytesseract.tesseract_cmd = tesseract_command
            image = Image.open(image_path)
            try:
                lines: List[OCRLine] = []
                try:
                    data = pytesseract.image_to_data(
                        image,
                        output_type=pytesseract.Output.DICT,
                        timeout=max(1, timeout_seconds),
                    )
                    previous = None
                    for idx, raw_text in enumerate(data.get("text", [])):
                        text = str(raw_text).strip()
                        if not text:
                            continue
                        left = float(data.get("left", [0])[idx])
                        top = float(data.get("top", [0])[idx])
                        width = float(data.get("width", [0])[idx])
                        height = float(data.get("height", [0])[idx])
                        group = tuple(data[k][idx] for k in ("block_num", "par_num", "line_num") if k in data)
                        confidence = _confidence(data["conf"][idx]) if "conf" in data else None
                        box = (left, top, left + width, top + height)
                        if group and group == previous:
                            line = lines[-1]
                            line.text += " " + text
                            x, y, x2, y2 = line.bbox
                            line.bbox = (min(x, left), min(y, top), max(x2, box[2]), max(y2, box[3]))
                            if confidence is not None and line.confidence is not None:
                                line.confidence = min(confidence, line.confidence)
                        else:
                            lines.append(OCRLine(text, confidence, box))
                        previous = group
                except AttributeError:
                    text = pytesseract.image_to_string(image, timeout=max(1, timeout_seconds)).strip()
                    lines = [OCRLine(text=text)] if text else []
            finally:
                close = getattr(image, "close", None)
                if callable(close):
                    close()
            return OCRResult("\n".join(line.text for line in lines), status.engine, status.version, True, lines=lines)

        if status.engine == "rapidocr_onnxruntime":
            from rapidocr_onnxruntime import RapidOCR  # type: ignore

            import cv2
            from backend.processing.ocr_geometry import original_box, prepare

            gray = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
            if gray is None:
                return OCRResult("", status.engine, status.version, True, "Decode failed", "OCR_INVALID_IMAGE")
            processed, inverse, meta = prepare(gray)
            engine = RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)
            result, _ = engine(cv2.cvtColor(processed, cv2.COLOR_GRAY2BGR))
            lines = []
            for item in result or []:
                if len(item) >= 2:
                    box = _flatten_box(item[0])
                    mapped = original_box(box, inverse, gray.shape) if box else None
                    lines.append(OCRLine(str(item[1]), _confidence(item[2]), mapped))
            return OCRResult("\n".join(line.text for line in lines), status.engine, status.version, True,
                             lines=lines, transform=meta)

        if status.engine == "paddleocr":
            from paddleocr import PaddleOCR  # type: ignore

            result = PaddleOCR(use_angle_cls=True, lang="en", show_log=False).ocr(str(image_path), cls=True)
            lines = []
            for block in result or []:
                for item in block or []:
                    if len(item) >= 2 and isinstance(item[1], (list, tuple)):
                        lines.append(OCRLine(str(item[1][0]), _confidence(item[1][1]) if len(item[1]) > 1 else None, _flatten_box(item[0])))
            return OCRResult("\n".join(line.text for line in lines), status.engine, status.version, True, lines=lines)
    except Exception as exc:
        error_text = str(exc)
        lowered = error_text.lower()
        code = (
            "OCR_TIMEOUT"
            if "timeout" in lowered
            else "OCR_INVALID_IMAGE"
            if "image" in type(exc).__name__.lower() or "cannot identify" in lowered
            else "OCR_FAILURE"
        )
        return OCRResult("", status.engine, status.version, True, f"OCR execution failed ({status.engine}): {type(exc).__name__}", code)

    return OCRResult("", status.engine, status.version, False, "Unsupported OCR engine.", "OCR_UNAVAILABLE")


def _run_terminable_process(command: Sequence[str], timeout_seconds: float) -> subprocess.CompletedProcess[str]:
    """Run and kill a worker if it exceeds the hard wall-clock timeout."""
    try:
        return subprocess.run(list(command), capture_output=True, text=True, timeout=max(0.1, float(timeout_seconds)), check=False)
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError("OCR worker exceeded the hard execution timeout.") from exc


def _run_isolated_ocr(
    image_path: Path,
    status: OCRStatus,
    timeout_seconds: int,
    tesseract_command: Optional[str] = None,
) -> OCRResult:
    command = [sys.executable, "-m", "backend.verification.ocr_worker", "--image", str(image_path), "--engine", status.engine, "--version", status.version, "--timeout", str(max(1, timeout_seconds))]
    if tesseract_command:
        command.extend(["--tesseract-command", tesseract_command])
    try:
        completed = _run_terminable_process(command, timeout_seconds)
    except TimeoutError as exc:
        return OCRResult("", status.engine, status.version, True, str(exc), "OCR_TIMEOUT")
    if completed.returncode != 0:
        return OCRResult("", status.engine, status.version, True, "OCR worker exited unexpectedly.", "OCR_WORKER_CRASH")
    try:
        result = OCRResult.from_dict(json.loads(completed.stdout))
        result.engine = status.engine
        result.version = status.version
        return result
    except (json.JSONDecodeError, TypeError, ValueError) as exc:
        return OCRResult("", status.engine, status.version, True, f"OCR worker returned malformed output: {type(exc).__name__}", "OCR_WORKER_CRASH")


def read_image_with_ocr(
    image_path: Path,
    preferred_engine: str = "auto",
    timeout_seconds: int = 30,
    isolated: bool = True,
    tesseract_command: Optional[str] = None,
) -> OCRResult:
    """Run OCR with a hard worker timeout by default.

    ``isolated=False`` is retained for deterministic unit tests that inject a fake
    engine module. Production callers must use the default isolated worker.
    """
    status = detect_ocr_engine(preferred_engine, tesseract_command=tesseract_command)
    if not status.available:
        return OCRResult("", "none", "n/a", False, status.reason, "OCR_UNAVAILABLE")
    if not image_path.exists() or not image_path.is_file():
        return OCRResult("", status.engine, status.version, True, f"Image file not found: {image_path}", "OCR_INVALID_IMAGE")
    if isolated:
        return _run_isolated_ocr(image_path, status, timeout_seconds, tesseract_command=tesseract_command)
    return _run_ocr_engine(image_path, status, timeout_seconds, tesseract_command=tesseract_command, validate_input=False)
