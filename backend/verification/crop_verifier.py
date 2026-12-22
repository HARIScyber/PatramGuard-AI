"""Targeted crop generation and spatial clip re-reading verification."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from backend.processing.image_preprocessing import crop_and_enhance_region
from backend.schemas.models import RawExtractedField
from backend.verification.evidence_checker import similarity_ratio


def verify_field_crop(
    field: RawExtractedField,
    document_path: Path,
    page_image_path: Optional[Path],
    crop_output_path: Path,
    dpi: int = 150,
) -> Dict[str, Any]:
    """Generate an enhanced evidence crop and re-read text from the clipped PDF region."""
    if field.bbox is None:
        return {
            "crop_image_path": None,
            "crop_value": None,
            "crop_agreement": None,
            "note": "No bounding box coordinates available for crop verification.",
        }

    b = field.bbox
    saved_crop: Optional[Path] = None
    if page_image_path and page_image_path.exists():
        saved_crop = crop_and_enhance_region(
            image_path=page_image_path,
            bbox=(b.x1, b.y1, b.x2, b.y2),
            output_path=crop_output_path,
            padding_px=10,
            upscale_factor=2.0,
        )

    crop_text: Optional[str] = None
    agreement: Optional[float] = None
    note = "Enhanced crop image saved."

    # Genuinely spatial clip re-read on PDF documents via PyMuPDF
    if document_path.suffix.lower() == ".pdf" and document_path.exists():
        try:
            import pymupdf as fitz  # PyMuPDF

            scale = dpi / 72.0
            pad_pt = 4.0
            rect = fitz.Rect(
                max(0.0, b.x1 / scale - pad_pt),
                max(0.0, b.y1 / scale - pad_pt),
                b.x2 / scale + pad_pt,
                b.y2 / scale + pad_pt,
            )
            doc = fitz.open(str(document_path))
            try:
                pidx = max(0, min(len(doc) - 1, field.page_number - 1))
                crop_text = doc[pidx].get_text("text", clip=rect).strip()
            finally:
                doc.close()

            if crop_text and field.value:
                # Full agreement if value appears directly inside clipped text, else fuzzy ratio
                if field.value.lower().strip() in crop_text.lower():
                    agreement = 1.0
                else:
                    agreement = similarity_ratio(field.value, crop_text)
                note = f"Spatial clip re-read completed (agreement={agreement:.2f})."
            elif not crop_text:
                agreement = 0.0
                note = "Spatial clip returned empty text."
        except Exception as exc:
            note = f"PDF crop re-read failed: {exc}"
    else:
        note = (
            "Raster image crop saved; OCR/Patram vision re-read requires GPU Patram 1.5 or OCR binary."
        )

    return {
        "crop_image_path": str(saved_crop) if saved_crop else None,
        "crop_value": crop_text,
        "crop_agreement": agreement,
        "note": note,
    }
