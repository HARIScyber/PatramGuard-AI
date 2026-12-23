"""Optional independent OCR reader pathway (PaddleOCR / RapidOCR / Tesseract).

Honesty rules:
- Gracefully reports availability without crashing when OCR packages are absent.
- Records exact engine name, version, and limitations on every call.
- Never fabricates OCR text when no engine is installed.
"""

from __future__ import annotations

import importlib.metadata as md
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class OCRStatus:
    available: bool
    engine: str
    version: str
    reason: str = ""


@dataclass
class OCRResult:
    text: str
    engine: str
    version: str
    available: bool
    error: Optional[str] = None


def _pkg_version(name: str) -> Optional[str]:
    try:
        return md.version(name)
    except md.PackageNotFoundError:
        return None


def detect_ocr_engine(preferred: str = "auto") -> OCRStatus:
    """Detect the configured or strongest available independent OCR engine installed locally."""
    pref = (preferred or "auto").strip().lower()
    if pref == "none":
        return OCRStatus(available=False, engine="none", version="n/a", reason="External OCR disabled by configuration (OCR_ENGINE=none).")

    def _check_paddle() -> Optional[OCRStatus]:
        v = _pkg_version("paddleocr")
        return OCRStatus(available=True, engine="paddleocr", version=v) if v else None

    def _check_rapid() -> Optional[OCRStatus]:
        v = _pkg_version("rapidocr-onnxruntime")
        return OCRStatus(available=True, engine="rapidocr_onnxruntime", version=v) if v else None

    def _check_tess() -> Optional[OCRStatus]:
        v = _pkg_version("pytesseract")
        if v and shutil.which("tesseract"):
            return OCRStatus(available=True, engine="tesseract", version=v)
        return None

    checks = {
        "paddleocr": _check_paddle,
        "rapidocr_onnxruntime": _check_rapid,
        "tesseract": _check_tess,
    }
    if pref in checks:
        hit = checks[pref]()
        if hit:
            return hit
        return OCRStatus(
            available=False,
            engine=pref,
            version="n/a",
            reason=f"Requested OCR engine '{pref}' is not installed locally.",
        )

    for fn in checks.values():
        hit = fn()
        if hit:
            return hit

    return OCRStatus(
        available=False,
        engine="none",
        version="n/a",
        reason=(
            "No independent OCR engine installed locally "
            "(checked paddleocr, rapidocr-onnxruntime, pytesseract+tesseract CLI)."
        ),
    )


def read_image_with_ocr(image_path: Path, preferred_engine: str = "auto") -> OCRResult:
    """Run independent OCR on a rendered page or cropped field image."""
    status = detect_ocr_engine(preferred_engine)
    if not status.available:
        return OCRResult(
            text="",
            engine="none",
            version="n/a",
            available=False,
            error=status.reason,
        )

    if not image_path.exists() or not image_path.is_file():
        return OCRResult(
            text="",
            engine=status.engine,
            version=status.version,
            available=True,
            error=f"Image file not found: {image_path}",
        )

    try:
        if status.engine == "paddleocr":
            from paddleocr import PaddleOCR  # type: ignore

            ocr = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
            res = ocr.ocr(str(image_path), cls=True)
            lines = []
            for block in res or []:
                for item in block or []:
                    if len(item) >= 2 and isinstance(item[1], (list, tuple)):
                        lines.append(str(item[1][0]))
            return OCRResult(text="\n".join(lines), engine="paddleocr", version=status.version, available=True)

        if status.engine == "rapidocr_onnxruntime":
            from rapidocr_onnxruntime import RapidOCR  # type: ignore

            ocr = RapidOCR()
            res, _ = ocr(str(image_path))
            lines = [str(item[1]) for item in (res or []) if len(item) >= 2]
            return OCRResult(text="\n".join(lines), engine="rapidocr_onnxruntime", version=status.version, available=True)

        if status.engine == "tesseract":
            import pytesseract  # type: ignore
            from PIL import Image

            txt = pytesseract.image_to_string(Image.open(image_path))
            return OCRResult(text=txt.strip(), engine="tesseract", version=status.version, available=True)
    except Exception as exc:
        return OCRResult(
            text="",
            engine=status.engine,
            version=status.version,
            available=True,
            error=f"OCR execution failed ({status.engine}): {exc}",
        )

    return OCRResult(text="", engine=status.engine, version=status.version, available=False, error="Unsupported OCR engine.")
