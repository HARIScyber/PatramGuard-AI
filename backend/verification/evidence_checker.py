"""Evidence grounding, contradiction detection, and confusable-character analysis."""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional, Tuple

from backend.schemas.models import RawExtractedField
from backend.verification.labels import LABELS, canonical, matches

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
    target = "\n".join(
        p.get("text") or "" for p in page_texts if int(p.get("page_number", 1)) == field.page_number
    )
    if additional_text:
        target += "\n" + additional_text
    if field.field_name in LABELS:
        grounded = any(
            canonical(field.field_name, m[1]) == canonical(field.field_name, field.value)
            for m in matches(field.field_name, target)
        )
    else:
        grounded = bool(re.search(r"(?<!\w)" + re.escape(val_norm) + r"(?!\w)", normalize_text(target)))
    if not grounded:
        notes.append("No matching value on the reported page. Model-supplied evidence was not trusted as source proof.")
    return grounded, float(grounded), notes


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

    name = field.field_name
    if name == "line_items":
        return False, []
    pattern = LABELS.get(name)
    if name == "gstin":
        pattern = r"\b(?:gstin|gst (?:no|number|id))\s*[:\-]?\s*([0-9A-Z]{15})"
    if not pattern:
        return False, []
    found_vals = {
        canonical(name, m[1]) for page in page_texts
        for m in re.finditer(pattern, page.get("text") or "", re.I | re.M)
    }
    if len(found_vals) > 1:
        return True, [
            f"Multiple conflicting '{field.field_name}' values found across document: {', '.join(sorted(found_vals))}."
        ]
    return False, []
