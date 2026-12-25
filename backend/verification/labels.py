"""Shared label grammar for native and OCR text. Each pattern captures one value."""
import re
from decimal import Decimal

DATE = r"(\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}|\d{1,2} +[A-Za-z]{3,9} +\d{4})"
SEP = r"[ \t]*[:#=–-]?[ \t]*(?:\r?\n[ \t]*)?"
UNIT = r"(?:INR|Rs\.?|₹|USD|\$|EUR|€|GBP|£|CAD|AUD|JPY|¥)"
NUMBER = r"-?(?:\d{1,3}(?:,\d{2})*,\d{3}|\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?"
MONEY = SEP + rf"(?:{UNIT}[ \t]*)?({NUMBER})(?![\d.,%]|\s*%)"
LABELS = {
    "invoice_number": r"\b(?:invoice[ \t]*(?:number|num|no|id|ref)\b\.?|inv\b[ \t]*(?:(?:number|num|no)\b\.?)?|invoice(?=[ \t]*[#:=]))"
    + SEP + r"(?=[A-Z0-9./-]*\d)([A-Z0-9][A-Z0-9./-]*)",
    "invoice_date": r"(?:\b(?:invoice[ \t]*date|bill[ \t]*date|date of issue|issued on|dated)\b|^[ \t]*date\b)" + SEP + DATE,
    "due_date": r"\b(?:due[ \t]*date|payment due(?: date)?)\b" + SEP + DATE,
    "vendor_name": r"\b(?:vendor|supplier|seller|from|company|billed by|merchant)(?: name)?[ \t]*[:-][ \t]*([^\r\n|]{2,100})",
    "customer_name": r"(?:\b(?:customer|buyer|bill to|billed to|applicant|holder)(?: name)?|^[ \t]*name)[ \t]*[:-][ \t]*([^\r\n|]{2,100})",
    "subtotal": r"\b(?:sub[ \t]*total|taxable (?:amount|value))\b" + MONEY,
    "tax_amount": r"\b(?:tax(?: amount)?|gst(?: amount)?|cgst *\+ *sgst|vat)\b" + MONEY,
    "discount": r"\bdiscount(?: amount)?\b" + MONEY,
    "total_amount": r"(?:\b(?:grand total|invoice (?:total|amount)|net payable|total payable|final total)\b|^[ \t]*total[ \t]*amount\b|^[ \t]*total\b)" + MONEY,
    "amount_paid": r"\b(?:amount paid|paid amount)\b" + MONEY,
    "balance_due": r"\b(?:balance due|amount due|outstanding balance)\b" + MONEY,
    "currency": rf"(?:\bcurrency\s*[:=]?\s*|(?<!\w))({UNIT})(?=\s*[-\d]|\s*$)",
    "line_items": r"^[ \t]*((?:item[ \t]*\d*[ \t]*:|[^\n|]{1,65}\|[ \t]*\d+[ \t]*\|)[^\r\n]{1,140})$",
}
FLAGS = re.IGNORECASE | re.MULTILINE
AMOUNTS = {name for name, pattern in LABELS.items() if pattern.endswith(MONEY)}


def canonical(name: str, value: str) -> str:
    value = value.strip()
    if name in AMOUNTS:
        value = re.sub(rf"^{UNIT}\s*", "", value, flags=re.I)
        if re.fullmatch(NUMBER, value):
            return format(Decimal(value.replace(",", "")), ".2f")
    return " ".join(value.casefold().split())


def matches(name: str, text: str):
    return re.finditer(LABELS[name], text, FLAGS)


def agreement(name: str, first: str, second: str) -> float:
    from backend.verification.evidence_checker import similarity_ratio

    if name in AMOUNTS or name.endswith(("_number", "_date")) or name in {"gstin", "currency"}:
        return float(canonical(name, first) == canonical(name, second))
    return similarity_ratio(first, second)
