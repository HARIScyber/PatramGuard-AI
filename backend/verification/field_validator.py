"""Deterministic field-level format and cross-field consistency validators."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from backend.schemas.models import RawExtractedField

DATE_FORMATS = (
    "%Y-%m-%d",
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%Y/%m/%d",
    "%d.%m.%Y",
    "%d %b %Y",
    "%d %B %Y",
    "%b %d, %Y",
    "%B %d, %Y",
)

UNREADABLE_TOKENS = {"???", "###", "illegible", "unreadable", "blurred", "[blank]", "n/a", "null", "none", "..."}


def parse_amount(value: Optional[str]) -> Optional[float]:
    if not value:
        return None
    cleaned = re.sub(r"[^0-9.\-]", "", value.replace(",", ""))
    if not cleaned or cleaned in ("-", "."):
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def parse_date(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    s = value.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def is_unreadable(value: Optional[str]) -> bool:
    if value is None:
        return True
    s = value.strip().lower()
    if not s or s in UNREADABLE_TOKENS:
        return True
    if s.count("?") >= 2 or "\ufffd" in s:
        return True
    return False


def validate_field_format(field: RawExtractedField) -> Tuple[bool, List[str]]:
    """Validate an individual field value against strict domain format rules."""
    errors: List[str] = []
    if field.model_abstained or is_unreadable(field.value):
        return False, ["UNREADABLE_OR_MISSING"]

    val = (field.value or "").strip()
    ftype = field.field_type.lower()
    fname = field.field_name.lower()

    if ftype == "amount" or "amount" in fname or "total" in fname or "subtotal" in fname:
        amt = parse_amount(val)
        if amt is None:
            errors.append(f"Invalid numeric amount '{val}'.")
        elif amt < 0:
            errors.append(f"Negative amount '{val}' requires review.")
    elif ftype == "date" or "date" in fname or fname == "dob":
        dt = parse_date(val)
        if dt is None:
            errors.append(f"Unrecognized date format '{val}'.")
        elif dt.year < 1900 or dt.year > 2050:
            errors.append(f"Out-of-range year {dt.year} in date '{val}'.")
    elif ftype == "gstin" or fname == "gstin":
        if not re.fullmatch(r"[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]", val.upper()):
            errors.append(f"Invalid GSTIN format '{val}'.")
    elif ftype == "pan" or fname == "pan_number":
        if not re.fullmatch(r"[A-Z]{5}[0-9]{4}[A-Z]", val.upper()):
            errors.append(f"Invalid PAN format '{val}'.")
    elif ftype == "aadhaar" or fname == "aadhaar_number":
        digits = re.sub(r"\s+", "", val)
        if not re.fullmatch(r"\d{12}", digits):
            errors.append(f"Invalid Aadhaar format '{val}' (expected 12 digits).")
    elif ftype == "email" or "email" in fname:
        if not re.fullmatch(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", val):
            errors.append(f"Invalid email format '{val}'.")
    elif ftype == "phone" or "phone" in fname:
        digits = re.sub(r"\D", "", val)
        if len(digits) < 7 or len(digits) > 15:
            errors.append(f"Invalid phone number length '{val}'.")
    elif ftype == "ifsc" or "ifsc" in fname:
        if not re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}", val.upper()):
            errors.append(f"Invalid IFSC code '{val}'.")
    elif ftype in ("invoice_number", "id_number"):
        if len(val) < 3 or not re.search(r"[0-9]", val):
            errors.append(f"Suspicious ID/invoice number '{val}'.")

    return len(errors) == 0, errors


def validate_cross_fields(fields: List[RawExtractedField]) -> Dict[str, List[str]]:
    """Run cross-field consistency checks (totals math, date order, duplicates)."""
    cross_errors: Dict[str, List[str]] = {f.field_name: [] for f in fields}
    by_name: Dict[str, RawExtractedField] = {}
    for f in fields:
        if f.field_name not in by_name:
            by_name[f.field_name] = f

    # 1. Invoice math: subtotal + tax_amount == total_amount
    sub = parse_amount(by_name["subtotal"].value) if "subtotal" in by_name else None
    tax = parse_amount(by_name["tax_amount"].value) if "tax_amount" in by_name else None
    tot = parse_amount(by_name["total_amount"].value) if "total_amount" in by_name else None
    if sub is not None and tax is not None and tot is not None:
        expected = round(sub + tax, 2)
        if abs(expected - tot) > max(1.0, 0.01 * expected):
            msg = f"Math mismatch: subtotal ({sub:.2f}) + tax ({tax:.2f}) = {expected:.2f} != total ({tot:.2f})."
            for key in ("subtotal", "tax_amount", "total_amount"):
                if key in cross_errors:
                    cross_errors[key].append(msg)

    # 2. Date chronology: due_date >= invoice_date
    inv_dt = parse_date(by_name["invoice_date"].value) if "invoice_date" in by_name else None
    due_dt = parse_date(by_name["due_date"].value) if "due_date" in by_name else None
    if inv_dt and due_dt and due_dt < inv_dt:
        msg = f"Date inconsistency: due_date ({due_dt.date()}) precedes invoice_date ({inv_dt.date()})."
        cross_errors["due_date"].append(msg)
        cross_errors["invoice_date"].append(msg)

    # 3. Duplicate field names with conflicting values
    values_by_name: Dict[str, List[str]] = {}
    for f in fields:
        if f.value:
            values_by_name.setdefault(f.field_name, []).append(f.value.strip())
    for fname, vals in values_by_name.items():
        if len(set(v.lower() for v in vals)) > 1:
            msg = f"Conflicting values extracted for '{fname}': {', '.join(sorted(set(vals)))}."
            cross_errors[fname].append(msg)

    return cross_errors
