"""PDF & image page rendering and PyMuPDF text/bounding-box extraction."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List

from PIL import Image


@dataclass
class PageExtraction:
    page_number: int
    image_path: Path
    width: int
    height: int
    text: str
    lines: List[Dict[str, Any]] = field(default_factory=list)
    hidden_text_snippets: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


def _is_nearly_white(color_int: int) -> bool:
    r = (color_int >> 16) & 0xFF
    g = (color_int >> 8) & 0xFF
    b = color_int & 0xFF
    return r >= 235 and g >= 235 and b >= 235


def extract_pdf_pages(
    pdf_path: Path,
    output_dir: Path,
    document_id: str,
    dpi: int = 150,
    max_pages: int = 20,
) -> TupleResult:
    """Render PDF pages to PNG and extract native text, line bboxes, and hidden-text hints."""
    import pymupdf as fitz  # PyMuPDF

    output_dir.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(str(pdf_path))
    pdf_metadata: Dict[str, Any] = {
        k: str(v) for k, v in (doc.metadata or {}).items() if v is not None
    }
    pdf_metadata["page_count"] = len(doc)
    pdf_metadata["is_encrypted"] = bool(doc.is_encrypted)

    pages: List[PageExtraction] = []
    scale = dpi / 72.0
    mat = fitz.Matrix(scale, scale)

    try:
        for idx in range(min(len(doc), max_pages)):
            page = doc[idx]
            pno = idx + 1
            pix = page.get_pixmap(matrix=mat, alpha=False)
            img_path = output_dir / f"{document_id}_p{pno}.png"
            pix.save(str(img_path))

            lines: List[Dict[str, Any]] = []
            hidden_snippets: List[str] = []
            text_dict = page.get_text("dict")
            page_plain_lines: List[str] = []

            for block in text_dict.get("blocks", []):
                if block.get("type") != 0:
                    continue
                for line in block.get("lines", []):
                    spans = line.get("spans", [])
                    line_text = "".join(s.get("text", "") for s in spans).strip()
                    if not line_text:
                        continue
                    page_plain_lines.append(line_text)
                    lb = line.get("bbox", [0, 0, 0, 0])
                    lines.append(
                        {
                            "text": line_text,
                            "bbox": {
                                "x1": round(lb[0] * scale, 1),
                                "y1": round(lb[1] * scale, 1),
                                "x2": round(lb[2] * scale, 1),
                                "y2": round(lb[3] * scale, 1),
                                "page_width": float(pix.width),
                                "page_height": float(pix.height),
                                "coordinate_system": "pixel",
                            },
                        }
                    )
                    # Check suspicious hidden text (tiny font or nearly white color)
                    for span in spans:
                        stext = (span.get("text") or "").strip()
                        if not stext:
                            continue
                        size = float(span.get("size", 10.0))
                        color = int(span.get("color", 0))
                        if size < 2.5 or _is_nearly_white(color):
                            hidden_snippets.append(stext[:200])

            pages.append(
                PageExtraction(
                    page_number=pno,
                    image_path=img_path,
                    width=int(pix.width),
                    height=int(pix.height),
                    text="\n".join(page_plain_lines),
                    lines=lines,
                    hidden_text_snippets=hidden_snippets,
                    metadata={"dpi": dpi, "pdf_width_pt": page.rect.width, "pdf_height_pt": page.rect.height},
                )
            )
    finally:
        doc.close()

    return TupleResult(pages=pages, metadata=pdf_metadata)


def extract_image_page(
    image_path: Path,
    output_dir: Path,
    document_id: str,
) -> TupleResult:
    """Normalize an uploaded JPG/PNG to a page PNG preserving original dimensions."""
    output_dir.mkdir(parents=True, exist_ok=True)
    with Image.open(image_path) as img:
        rgb = img.convert("RGB")
        width, height = rgb.size
        out_path = output_dir / f"{document_id}_p1.png"
        rgb.save(str(out_path), format="PNG")
        meta = {
            "page_count": 1,
            "original_format": img.format or image_path.suffix.lstrip(".").upper(),
            "width": width,
            "height": height,
        }

    return TupleResult(
        pages=[
            PageExtraction(
                page_number=1,
                image_path=out_path,
                width=width,
                height=height,
                text="",
                lines=[],
                hidden_text_snippets=[],
                metadata={"source_type": "raster_image"},
            )
        ],
        metadata=meta,
    )


@dataclass
class TupleResult:
    pages: List[PageExtraction]
    metadata: Dict[str, Any]
