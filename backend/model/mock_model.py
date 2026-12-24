"""Clearly labelled TEST-ONLY fallback extractor used when Patram 1.5 - 7B cannot run.

IMPORTANT:
- This module is NEVER Patram 1.5 inference.
- Every output is tagged with ``is_mock=True`` and ``model_name="mock_test_only:heuristic_extractor"``.
- For real uploaded PDFs/documents, it extracts real text/key-values from the document's
  actual PyMuPDF text layer so end-to-end document workflows work honestly without
  fabricating hardcoded demo answers.
"""

from __future__ import annotations

import re
import uuid
from typing import Dict, List, Optional, Tuple

from backend.schemas.models import (
    BoundingBox,
    ExtractionTask,
    FieldCriticality,
    RawExtractedField,
)

MOCK_MODEL_NAME = "heuristic_test_only:pymupdf_regex_extractor"

# Generic document field label patterns for honest real-document heuristic extraction
FIELD_PATTERNS: List[Tuple[str, str, str, FieldCriticality]] = [
    ("invoice_number", "invoice_number", r"(?:invoice\s*(?:number|num|no|#)|inv\b\s*#?)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-\/]{2,24})", FieldCriticality.HIGH),
    ("invoice_date", "date", r"(?:invoice\s*date|bill\s*date|date\s*of\s*issue|dated|date)\s*[:\-]?\s*(\d{1,4}[\-\/\.]\d{1,2}[\-\/\.]\d{1,4}|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})", FieldCriticality.HIGH),
    ("due_date", "date", r"(?:due\s*date|payment\s*due)\s*[:\-]?\s*(\d{1,4}[\-\/\.]\d{1,2}[\-\/\.]\d{1,4}|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})", FieldCriticality.MEDIUM),
    ("vendor_name", "name", r"(?:vendor|supplier|seller|from|company|billed\s*by|merchant)\s*[:\-]\s*([^\n\r]{2,80})", FieldCriticality.MEDIUM),
    ("customer_name", "name", r"(?:customer|buyer|bill\s*to|billed\s*to|name|applicant|holder)\s*[:\-]\s*([^\n\r]{2,80})", FieldCriticality.MEDIUM),
    ("gstin", "gstin", r"(?:gstin|gst\s*(?:no|number|id)?)\s*[:\-]?\s*([0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}|[0-9A-Z]{15})", FieldCriticality.CRITICAL),
    ("pan_number", "pan", r"(?:pan|permanent\s*account\s*number)\s*[:\-]?\s*([A-Z]{5}[0-9]{4}[A-Z]{1}|[A-Z0-9]{10})", FieldCriticality.CRITICAL),
    ("aadhaar_number", "aadhaar", r"(?:aadhaar|aadhar|uid)\s*[:\-]?\s*(\d{4}\s?\d{4}\s?\d{4})", FieldCriticality.CRITICAL),
    ("id_number", "id_number", r"(?:id\s*(?:no|number)|document\s*id|ref(?:erence)?\s*(?:no|number)|roll\s*no)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-\/]{3,28})", FieldCriticality.HIGH),
    ("email", "email", r"(?:email|e\-mail)\s*[:\-]?\s*([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})", FieldCriticality.MEDIUM),
    ("phone", "phone", r"(?:phone|mobile|tel|contact)\s*[:\-]?\s*(\+?\d[\d\s\-]{7,16}\d)", FieldCriticality.MEDIUM),
    ("address", "address", r"(?:address|location|registered\s*office)\s*[:\-]\s*([^\n\r]{5,140})", FieldCriticality.LOW),
    ("subtotal", "amount", r"(?:sub\s*total|subtotal|taxable\s*(?:amount|value))\s*[:\-]?\s*(?:INR|Rs\.?|₹|USD|\$|EUR|€)?\s*([\d,]+(?:\.\d{1,2})?)", FieldCriticality.HIGH),
    ("tax_amount", "amount", r"(?:tax(?:\s*amount)?|gst(?:\s*amount)?|cgst\s*\+\s*sgst|vat)\s*[:\-]?\s*(?:INR|Rs\.?|₹|USD|\$|EUR|€)?\s*([\d,]+(?:\.\d{1,2})?)", FieldCriticality.HIGH),
    ("total_amount", "amount", r"(?<!sub )\b(?:grand\s*total|total\s*amount|amount\s*due|net\s*payable|invoice\s*total|total)\s*[:\-]?\s*(?:INR|Rs\.?|₹|USD|\$|EUR|€)?\s*([\d,]+(?:\.\d{1,2})?)", FieldCriticality.CRITICAL),
    ("ifsc_code", "ifsc", r"(?:ifsc(?:\s*code)?)\s*[:\-]?\s*([A-Z]{4}0[A-Z0-9]{6})", FieldCriticality.HIGH),
    ("receipt_number", "id_number", r"(?:receipt\s*(?:number|num|no|#))\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-\/]{2,24})", FieldCriticality.HIGH),
    ("certificate_number", "id_number", r"(?:certificate\s*(?:number|num|no|#)|cert\s*no)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-\/]{2,24})", FieldCriticality.HIGH),
    ("application_id", "id_number", r"(?:application\s*(?:no|id|number))\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-\/]{2,24})", FieldCriticality.HIGH),
    ("dob", "date", r"(?:date\s*of\s*birth|dob|born)\s*[:\-]?\s*(\d{1,4}[\-\/\.]\d{1,2}[\-\/\.]\d{1,4})", FieldCriticality.HIGH),
]


def _find_bbox_for_value(value: str, lines_with_bbox: List[Dict]) -> Tuple[int, Optional[BoundingBox], str]:
    val_norm = " ".join(value.lower().split())
    if not val_norm:
        return 1, None, ""
    for line in lines_with_bbox:
        text = line.get("text", "")
        if val_norm in " ".join(text.lower().split()):
            b = line.get("bbox")
            bbox = BoundingBox(**b) if isinstance(b, dict) else None
            return int(line.get("page_number", 1)), bbox, text.strip()
    return 1, None, ""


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
    full_lines: List[Dict] = []
    combined_chunks: List[str] = []
    for page in page_texts:
        pno = int(page.get("page_number", 1))
        text = page.get("text", "") or ""
        if text.strip():
            combined_chunks.append(text)
        for line in page.get("lines", []):
            full_lines.append({**line, "page_number": pno})

    full_text = "\n".join(combined_chunks)
    fields: List[RawExtractedField] = []
    seen = set()

    # Check if document has no readable text
    if not full_text.strip():
        target = requested_fields or ["total_amount", "invoice_number", "invoice_date"]
        for fname in target:
            fields.append(
                RawExtractedField(
                    field_name=fname,
                    field_type="text",
                    value=None,
                    raw_value=None,
                    page_number=1,
                    evidence_text="",
                    bbox=None,
                    model_reported_confidence=0.0,
                    model_abstained=True,
                    criticality=FieldCriticality.HIGH if "total" in fname or "id" in fname else FieldCriticality.MEDIUM,
                )
            )
        return {
            "model_name": MOCK_MODEL_NAME,
            "is_mock": True,
            "real_patram_inference": False,
            "task": task.value,
            "fields": fields,
            "raw_response": (
                "[TEST-ONLY FALLBACK] No readable text layer found in document. "
                "Real Patram 1.5 - 7B vision inference is unavailable in this environment."
            ),
            "abstention_detected": True,
        }

    # Explicit label extraction
    for fname, ftype, pattern, crit in FIELD_PATTERNS:
        if requested_fields and fname not in requested_fields:
            continue
        match = re.search(pattern, full_text, flags=re.IGNORECASE)
        if not match:
            if requested_fields and fname in requested_fields:
                seen.add(fname)
                fields.append(
                    RawExtractedField(
                        field_name=fname,
                        field_type=ftype,
                        value=None,
                        page_number=1,
                        evidence_text="",
                        model_reported_confidence=0.0,
                        model_abstained=True,
                        criticality=crit,
                    )
                )
            continue

        value = match.group(1).strip(" \t\r\n,;.")
        # Avoid capturing full line spillover for names
        if ftype == "name" and len(value) > 60:
            value = value[:60].strip()

        page_no, bbox, ev_text = _find_bbox_for_value(value, full_lines)
        if not ev_text:
            ev_text = match.group(0).strip()

        q_score = (quality_scores or {}).get(page_no, 0.85)
        reported_conf = round(max(0.2, min(0.92, 0.55 + 0.35 * q_score)), 3)

        fields.append(
            RawExtractedField(
                field_name=fname,
                field_type=ftype,
                value=value,
                raw_value=match.group(0).strip(),
                page_number=page_no,
                evidence_text=ev_text,
                bbox=bbox,
                model_reported_confidence=reported_conf,
                model_abstained=False,
                criticality=crit,
            )
        )
        seen.add(fname)

    # Also support arbitrary requested fields or VQA questions by searching key:value lines
    if requested_fields:
        for req in requested_fields:
            if req in seen:
                continue
            label = re.escape(req.replace("_", " "))
            m = re.search(rf"{label}\s*[:\-]\s*([^\n\r]{{1,100}})", full_text, flags=re.IGNORECASE)
            if m:
                val = m.group(1).strip()
                pno, bbox, ev_text = _find_bbox_for_value(val, full_lines)
                fields.append(
                    RawExtractedField(
                        field_name=req,
                        field_type="text",
                        value=val,
                        raw_value=m.group(0).strip(),
                        page_number=pno,
                        evidence_text=ev_text or m.group(0).strip(),
                        bbox=bbox,
                        model_reported_confidence=0.68,
                        model_abstained=False,
                        criticality=FieldCriticality.MEDIUM,
                    )
                )
            else:
                fields.append(
                    RawExtractedField(
                        field_name=req,
                        field_type="text",
                        value=None,
                        page_number=1,
                        evidence_text="",
                        model_reported_confidence=0.0,
                        model_abstained=True,
                        criticality=FieldCriticality.MEDIUM,
                    )
                )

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
                    model_reported_confidence=min(0.85, 0.35 + 0.15 * best_hits),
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
                    model_reported_confidence=0.0,
                    model_abstained=True,
                    criticality=FieldCriticality.MEDIUM,
                )
            )

    if not fields:
        fields.append(RawExtractedField(field_name="unreadable_document", field_type="text", value=None, model_abstained=True))

    return {
        "request_id": str(uuid.uuid4()),
        "model_name": MOCK_MODEL_NAME,
        "is_mock": True,
        "real_patram_inference": False,
        "task": task.value,
        "fields": fields,
        "raw_response": (
            f"[TEST-ONLY FALLBACK] Extracted {len([f for f in fields if f.value])} grounded field(s) "
            f"from available document text or OCR. Not real Patram 1.5 - 7B inference."
        ),
        "abstention_detected": any(f.model_abstained for f in fields),
    }
