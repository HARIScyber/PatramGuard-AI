"""Clearly labelled TEST-ONLY fallback extractor used when Patram 1.5 - 7B cannot run.

IMPORTANT:
- This module is NEVER Patram 1.5 inference.
- Every output is tagged with ``is_mock=True`` and ``model_name="heuristic_test_only:pymupdf_regex_extractor"``.
- For real uploaded PDFs/documents, it extracts real text/key-values from the document's
  actual PyMuPDF text layer so end-to-end document workflows work honestly without
  fabricating hardcoded demo answers.
"""

from __future__ import annotations

import re
import uuid
from typing import Dict, List, Optional, Tuple

from backend.verification.labels import FLAGS, LABELS, canonical
from backend.schemas.models import (
    BoundingBox,
    ExtractionTask,
    FieldCriticality,
    RawExtractedField,
)

MOCK_MODEL_NAME = "heuristic_test_only:pymupdf_regex_extractor"

# Generic document field label patterns for honest real-document heuristic extraction
FIELD_PATTERNS: List[Tuple[str, str, str, FieldCriticality]] = [
    ("invoice_number", "invoice_number", LABELS["invoice_number"], FieldCriticality.HIGH),
    ("invoice_date", "date", LABELS["invoice_date"], FieldCriticality.HIGH),
    ("due_date", "date", LABELS["due_date"], FieldCriticality.MEDIUM),
    ("vendor_name", "name", LABELS["vendor_name"], FieldCriticality.MEDIUM),
    ("customer_name", "name", LABELS["customer_name"], FieldCriticality.MEDIUM),
    ("gstin", "gstin", r"(?:gstin|gst\s*(?:number\b|no\b\.?|id)?)\s*[:\-]?\s*([0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}|[0-9A-Z]{15})", FieldCriticality.CRITICAL),
    ("pan_number", "pan", r"(?:pan|permanent\s*account\s*number)\s*[:\-]?\s*([A-Z]{5}[0-9]{4}[A-Z]{1}|[A-Z0-9]{10})", FieldCriticality.CRITICAL),
    ("aadhaar_number", "aadhaar", r"(?:aadhaar|aadhar|uid)\s*[:\-]?\s*(\d{4}\s?\d{4}\s?\d{4})", FieldCriticality.CRITICAL),
    ("id_number", "id_number", r"(?:id\s*(?:number\b|no\b\.?)|document\s*id|ref(?:erence)?\s*(?:number\b|no\b\.?)|roll\s*no)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-\/]{3,28})", FieldCriticality.HIGH),
    ("email", "email", r"(?:email|e\-mail)\s*[:\-]?\s*([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})", FieldCriticality.MEDIUM),
    ("phone", "phone", r"(?:phone|mobile|tel|contact)\s*[:\-]?\s*(\+?\d[\d\s\-]{7,16}\d)", FieldCriticality.MEDIUM),
    ("address", "address", r"(?:address|location|registered\s*office)\s*[:\-]\s*([^\n\r]{5,140})", FieldCriticality.LOW),
    ("subtotal", "amount", LABELS["subtotal"], FieldCriticality.HIGH),
    ("tax_amount", "amount", LABELS["tax_amount"], FieldCriticality.HIGH),
    ("total_amount", "amount", LABELS["total_amount"], FieldCriticality.CRITICAL),
    ("ifsc_code", "ifsc", r"(?:ifsc(?:\s*code)?)\s*[:\-]?\s*([A-Z]{4}0[A-Z0-9]{6})", FieldCriticality.HIGH),
    ("receipt_number", "id_number", r"(?:receipt\s*(?:number\b|num\b|no\b\.?|#))\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-\/]{2,24})", FieldCriticality.HIGH),
    ("certificate_number", "id_number", r"(?:certificate\s*(?:number\b|num\b|no\b\.?|#)|cert\s*no)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-\/]{2,24})", FieldCriticality.HIGH),
    ("application_id", "id_number", r"(?:application\s*(?:number\b|no\b\.?|id\b))\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-\/]{2,24})", FieldCriticality.HIGH),
    ("dob", "date", r"(?:date\s*of\s*birth|dob|born)\s*[:\-]?\s*(\d{1,4}[\-\/\.]\d{1,2}[\-\/\.]\d{1,4})", FieldCriticality.HIGH),
    ("discount", "amount", LABELS["discount"], FieldCriticality.HIGH),
    ("amount_paid", "amount", LABELS["amount_paid"], FieldCriticality.HIGH),
    ("balance_due", "amount", LABELS["balance_due"], FieldCriticality.HIGH),
    ("currency", "currency", LABELS["currency"], FieldCriticality.HIGH),
    ("line_items", "text", LABELS["line_items"], FieldCriticality.MEDIUM),
]


def extract_with_mock_heuristic(
    page_texts: List[Dict],
    task: ExtractionTask = ExtractionTask.GENERAL,
    question: Optional[str] = None,
    requested_fields: Optional[List[str]] = None,
    quality_scores: Optional[Dict[int, float]] = None,
) -> Dict:
    """Extract fields honestly from actual document text (TEST-ONLY fallback).

    Note: This never invents values for absent fields. If a field cannot be read
    from the document text layer (e.g., blurred/blank image without OCR), it
    explicitly emits ``model_abstained=True`` with ``value=None``.
    """
    full_lines = [
        {**line, "page_number": page.get("page_number", index)}
        for index, page in enumerate(page_texts, 1)
        for line in page.get("lines", [])
    ]
    fields: List[RawExtractedField] = []
    rules = {name: (kind, pattern, level) for name, kind, pattern, level in FIELD_PATTERNS}
    required = set(requested_fields or [])
    if not requested_fields and (task == ExtractionTask.INVOICE or not any(
        (page.get("text") or "").strip() for page in page_texts
    )):
        required.update(("invoice_number", "invoice_date", "total_amount"))

    for name in dict.fromkeys(requested_fields or rules):
        kind, pattern, level = rules.get(name, (
            "text", rf"^[ \t]*{re.escape(name.replace('_', ' '))}[ \t]*[:\-][ \t]*([^\n\r]{{1,100}})",
            FieldCriticality.MEDIUM,
        ))
        found = set()
        for index, page in enumerate(page_texts, 1):
            text = page.get("text") or ""
            rows = text.split("\n")
            previous_offset = row = 0
            lines = page.get("lines") or []
            for match in re.finditer(pattern, text, FLAGS):
                value = match[1].strip(" \t\r\n,;.")
                key = canonical(name, value)
                if not value or (key in found and name != "line_items"):
                    continue
                found.add(key)
                row += text.count("\n", previous_offset, match.start(1))
                previous_offset = match.start(1)
                source = rows[row].strip()
                line = lines[row] if row < len(lines) else {}
                box = line.get("bbox") if line.get("text", "").strip() == source else None
                evidence = match[0].strip() if "\n" in match[0].strip() else source
                fields.append(RawExtractedField(
                    field_name=name, field_type=kind, value=value, raw_value=match[0].strip(),
                    page_number=page.get("page_number", index), evidence_text=evidence,
                    bbox=BoundingBox(**box) if box else None, criticality=level,
                ))
        if not found and name in required:
            fields.append(RawExtractedField(
                field_name=name, field_type=kind, value=None, model_abstained=True, criticality=level,
            ))

    if task == ExtractionTask.VQA and question:
        q_tokens = [t for t in re.findall(r"[a-z0-9]+", question.lower()) if len(t) > 2]
        best_line = None
        best_hits = 0
        for line in full_lines:
            l_text = line.get("text", "")
            l_low = l_text.lower()
            hits = sum(1 for tok in q_tokens if tok in l_low)
            if hits > best_hits:
                best_hits = hits
                best_line = line
        if best_line and best_hits > 0:
            b = best_line.get("bbox")
            fields.append(
                RawExtractedField(
                    field_name="vqa_answer",
                    field_type="text",
                    value=best_line["text"].strip(),
                    raw_value=best_line["text"].strip(),
                    page_number=int(best_line.get("page_number", 1)),
                    evidence_text=best_line["text"].strip(),
                    bbox=BoundingBox(**b) if isinstance(b, dict) else None,

                    model_abstained=False,
                    criticality=FieldCriticality.MEDIUM,
                )
            )
        else:
            fields.append(
                RawExtractedField(
                    field_name="vqa_answer",
                    field_type="text",
                    value=None,
                    page_number=1,
                    evidence_text="",

                    model_abstained=True,
                    criticality=FieldCriticality.MEDIUM,
                )
            )

    return {
        "request_id": str(uuid.uuid4()),
        "model_name": MOCK_MODEL_NAME,
        "is_mock": True,
        "real_patram_inference": False,
        "task": task.value,
        "fields": fields,
        "raw_response": (
            f"[TEST-ONLY FALLBACK] Extracted {len([f for f in fields if f.value])} grounded field(s) "
            f"from document text layer. Not real Patram 1.5 - 7B inference."
        ),
        "abstention_detected": any(f.model_abstained for f in fields),
    }
