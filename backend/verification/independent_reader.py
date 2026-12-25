"""Independent reading path (PyMuPDF text/layout & optional OCR) separate from Patram 1.5."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from backend.schemas.models import RawExtractedField
from backend.verification.labels import LABELS, canonical, matches

INDEPENDENT_PATTERNS: Dict[str, str] = {
    "gstin": r"\b([0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z])\b",
    "pan_number": r"\b([A-Z]{5}[0-9]{4}[A-Z])\b",
    "aadhaar_number": r"\b(\d{4}\s?\d{4}\s?\d{4})\b",
    "id_number": r"(?:id\s*(?:number\b|no\b\.?)|document\s*id|ref(?:erence)?\s*(?:number\b|no\b\.?)|roll\s*no)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-\/]{3,28})",
    "email": r"\b([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})\b",
    "phone": r"(?:phone|mobile|tel|contact)\s*[:\-]?\s*(\+?\d[\d\s\-]{7,16}\d)",
    "address": r"(?:address|location|registered\s*office)\s*[:\-]\s*([^\n\r]{5,140})",
    "dob": r"(?:date\s*of\s*birth|dob|born)\s*[:\-]?\s*(\d{1,4}[\-\/\.]\d{1,2}[\-\/\.]\d{1,4})",
}


def independent_read_field(
    field: RawExtractedField,
    page_texts: List[Dict[str, Any]],
    primary_is_mock: bool = False,
) -> Tuple[Optional[str], str, bool]:
    """Read a field using a deterministic parser over PyMuPDF text/layout.

    Returns ``(value, method_name, shared_model)``.
    Honesty note:
    - When primary extraction is real Patram 1.5 (vision VLM), this PyMuPDF/regex reader is
      genuinely independent (`shared_model=False`).
    - When primary extraction is the test-only heuristic fallback over the same PyMuPDF text
      layer, we explicitly report `shared_model=True` so we never exaggerate independence.
    """
    combined = "\n".join(p.get("text", "") or "" for p in page_texts)
    if not combined.strip():
        return None, "no_text_layer_available", True

    method = "pymupdf_native_text_shared" if primary_is_mock else "pymupdf_independent_reader"
    shared_model = primary_is_mock  # Honest tracking!

    value = extract_field_value_from_text(field.field_name, combined)
    if value is not None:
        return value, method, shared_model

    return None, method, shared_model


def extract_field_value_from_text(field_name: str, text: str) -> Optional[str]:
    """Extract a field-shaped value from OCR or native text without provenance claims."""
    if not text or not text.strip():
        return None

    if field_name in LABELS:
        values = {canonical(field_name, m[1]): m[1].strip() for m in matches(field_name, text)}
        return next(iter(values.values())) if len(values) == 1 else None

    pattern = INDEPENDENT_PATTERNS.get(field_name)
    if pattern:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return match.group(1).strip(" \t\r\n,;.")

    # Fallback: line-anchored key search
    label = re.escape(field_name.replace("_", " "))
    fallback_match = re.search(rf"{label}\s*[:\-]\s*([^\n\r]{{1,100}})", text, flags=re.IGNORECASE)
    if fallback_match:
        return fallback_match.group(1).strip(" \t\r\n,;.")

    return None
