"""Evidence grounding, contradiction detection, and confusable-character analysis."""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional, Tuple

from backend.schemas.models import RawExtractedField

CONFUSABLE_GROUPS = [
    ("0", "O"),
    ("1", "l", "I"),
    ("5", "S"),
    ("8", "B"),
    ("2", "Z"),
]


def normalize_text(s: Optional[str]) -> str:
    if not s:
        return ""
    return re.sub(r"\s+", " ", s.strip().lower())


def similarity_ratio(a: Optional[str], b: Optional[str]) -> float:
    na = normalize_text(a)
    nb = normalize_text(b)
    if not na and not nb:
        return 1.0
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    # Strip formatting punctuation for numeric/ID comparisons
    ca = re.sub(r"[^a-z0-9]", "", na)
    cb = re.sub(r"[^a-z0-9]", "", nb)
    if ca and ca == cb:
        return 0.99
    return round(SequenceMatcher(None, na, nb).ratio(), 3)


def check_evidence_grounding(
    field: RawExtractedField,
    page_texts: List[Dict[str, Any]],
    additional_text: Optional[str] = None,
) -> Tuple[bool, float, List[str]]:
    """Verify extracted value appears in actual document text and check multi-page contradictions."""
    notes: List[str] = []
    if field.model_abstained or not field.value:
        return False, 0.0, ["No value to ground in document evidence."]

    val_norm = normalize_text(field.value)
    val_compact = re.sub(r"[^a-z0-9]", "", val_norm)
    target_page_text = ""
    all_text = ""

    for p in page_texts:
        txt = p.get("text", "") or ""
        all_text += "\n" + txt
        if int(p.get("page_number", 1)) == field.page_number:
            target_page_text = txt
    if additional_text:
        target_page_text = f"{target_page_text}\n{additional_text}"
        all_text += "\n" + additional_text

    page_norm = normalize_text(target_page_text)
    all_norm = normalize_text(all_text)

    if not all_norm:
        notes.append("No extracted text layer available for text-level evidence grounding.")
        return False, 0.0, notes

    if val_norm in page_norm or (val_compact and val_compact in re.sub(r"[^a-z0-9]", "", page_norm)):
        overlap = 1.0
        grounded = True
    elif val_norm in all_norm:
        overlap = 0.85
        grounded = True
        notes.append(f"Value found on a different page than reported page {field.page_number}.")
    else:
        tokens = [t for t in re.findall(r"[a-z0-9]+", val_norm) if len(t) > 1]
        if tokens:
            hits = sum(1 for t in tokens if t in all_norm)
            overlap = round(hits / len(tokens), 3)
        else:
            overlap = 0.0
        grounded = overlap >= 0.8
        if not grounded:
            notes.append(f"Weak evidence grounding (token overlap={overlap:.2f}); model-supplied evidence was not trusted as source proof.")

    return grounded, overlap, notes


def detect_confusable_characters(field: RawExtractedField) -> Tuple[bool, List[str]]:
    """Flag identifier/numeric fields containing visually confusable characters (O/0, I/l/1, S/5, B/8)."""
    if not field.value:
        return False, []

    fname = field.field_name.lower()
    ftype = field.field_type.lower()
    is_id_or_num = ftype in ("amount", "gstin", "pan", "aadhaar", "invoice_number", "id_number", "date") or any(
        k in fname for k in ("id", "number", "no", "total", "amount", "gst", "pan", "aadhaar")
    )
    if not is_id_or_num:
        return False, []

    val = field.value.strip()
    details: List[str] = []

    if ftype in ("amount", "aadhaar"):
        for ch in ("O", "o", "l", "I", "S", "B"):
            if ch in val:
                details.append(f"Suspicious letter '{ch}' in numeric field '{field.field_name}'.")
    elif ftype in ("gstin", "pan", "invoice_number", "id_number"):
        # Flag mixed ambiguous pairs inside the same token
        if re.search(r"[0-9]", val) and re.search(r"[OIl]", val):
            details.append(f"Mixed digits and confusable letters (O/I/l) in '{val}'.")

    return len(details) > 0, details


def detect_document_contradictions(
    field: RawExtractedField,
    page_texts: List[Dict[str, Any]],
) -> Tuple[bool, List[str]]:
    """Check if the document itself contains conflicting values for the same labeled field."""
    if not field.value:
        return False, []

    label_map = {
        "total_amount": r"(?:grand\s*total|total\s*amount|amount\s*due|invoice\s*total|net\s*payable)\s*[:\-]?\s*(?:INR|Rs\.?|₹|USD|\$)?\s*([\d,]+(?:\.\d{1,2})?)",
        "invoice_number": r"(?:invoice\s*(?:number|num|no|#)|inv\b\s*#?)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-\/]{2,24})",
        "invoice_date": r"(?:invoice\s*date|bill\s*date|date\s*of\s*issue)\s*[:\-]?\s*(\d{1,4}[\-\/\.]\d{1,2}[\-\/\.]\d{1,4})",
        "gstin": r"(?:gstin|gst\s*(?:no|number|id)?)\s*[:\-]?\s*([0-9A-Z]{15})",
    }
    pattern = label_map.get(field.field_name)
    if not pattern:
        return False, []

    found_vals = set()
    for p in page_texts:
        txt = p.get("text", "") or ""
        for m in re.finditer(pattern, txt, flags=re.IGNORECASE):
            val = m.group(1).strip().replace(",", "")
            if val:
                found_vals.add(val.lower())

    if len(found_vals) > 1:
        return True, [
            f"Multiple conflicting '{field.field_name}' values found across document: {', '.join(sorted(found_vals))}."
        ]
    return False, []
