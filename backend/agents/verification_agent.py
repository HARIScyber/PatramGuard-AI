"""Verification Agent: independent reading, validation, evidence grounding, and crop re-reading."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from backend.config import Settings
from backend.schemas.models import RawExtractedField, VerificationOutcome
from backend.verification.crop_verifier import verify_field_crop
from backend.verification.evidence_checker import (
    check_evidence_grounding,
    detect_confusable_characters,
    detect_document_contradictions,
    similarity_ratio,
)
from backend.verification.field_validator import (
    is_unreadable,
    validate_cross_fields,
    validate_field_format,
)
from backend.verification.independent_reader import independent_read_field
from backend.verification.ocr_reader import detect_ocr_engine


class VerificationAgent:
    name = "VerificationAgent"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def verify_fields(
        self,
        document_id: str,
        document_path: Path,
        fields: List[RawExtractedField],
        pages: List[Dict[str, Any]],
        primary_is_mock: bool = True,
    ) -> List[VerificationOutcome]:
        cross_errors_map = validate_cross_fields(fields)
        page_img_map = {int(p["page_number"]): Path(p["image_path"]) for p in pages}
        crops_dir = self.settings.storage_path / "crops"
        ocr_status = detect_ocr_engine(self.settings.ocr_engine)
        ocr_engine_label = (
            f"{ocr_status.engine}:{ocr_status.version}"
            if ocr_status.available
            else "pymupdf_native_text (no external OCR installed)"
        )

        outcomes: List[VerificationOutcome] = []
        for idx, field in enumerate(fields):
            notes: List[str] = []

            # 1. Unreadable / abstained check
            unreadable = field.model_abstained or is_unreadable(field.value)

            # 2. Format & cross-field checks
            fmt_ok, fmt_errs = validate_field_format(field)
            x_errs = cross_errors_map.get(field.field_name, [])
            x_ok = len(x_errs) == 0

            # 3. Independent reader
            ind_val, ind_method, shared_model = independent_read_field(
                field=field, page_texts=pages, primary_is_mock=primary_is_mock
            )
            ind_agree = similarity_ratio(field.value, ind_val) if (field.value and ind_val) else 0.0
            limitation = (
                "Primary and independent readers share the PyMuPDF text layer in test-only heuristic mode; correlated errors are possible."
                if shared_model
                else None
            )
            if limitation:
                notes.append(f"Limitation: {limitation}")

            # 4. Evidence grounding
            ev_grounded, ev_overlap, ev_notes = check_evidence_grounding(field, pages)
            notes.extend(ev_notes)

            # 5. Confusable characters & multi-page contradictions
            conf_flag, conf_details = detect_confusable_characters(field)
            contra_flag, contra_details = detect_document_contradictions(field, pages)

            # 6. Crop-based spatial re-reading
            crop_path = crops_dir / f"{document_id}_p{field.page_number}_{idx}_{field.field_name}.png"
            crop_res = verify_field_crop(
                field=field,
                document_path=document_path,
                page_image_path=page_img_map.get(field.page_number),
                crop_output_path=crop_path,
            )
            if crop_res.get("note"):
                notes.append(crop_res["note"])

            outcomes.append(
                VerificationOutcome(
                    independent_value=ind_val,
                    independent_method=ind_method,
                    verifier_model_id="deterministic:pymupdf_regex_v1",
                    verifier_model_revision="local",
                    ocr_engine=ocr_engine_label,
                    evidence_source="pdf_text_and_spatial_clip" if document_path.suffix.lower() == ".pdf" else "raster_image_no_ocr",
                    shared_model=shared_model,
                    correlated_error_limitation=limitation,
                    independent_agreement=ind_agree,
                    crop_value=crop_res.get("crop_value"),
                    crop_agreement=crop_res.get("crop_agreement"),
                    crop_image_path=crop_res.get("crop_image_path"),
                    format_valid=fmt_ok,
                    format_errors=fmt_errs,
                    cross_field_valid=x_ok,
                    cross_field_errors=x_errs,
                    evidence_grounded=ev_grounded,
                    evidence_overlap=ev_overlap,
                    confusable_chars_detected=conf_flag,
                    confusable_details=conf_details,
                    contradiction_detected=contra_flag,
                    contradiction_details=contra_details,
                    unreadable_detected=unreadable,
                    notes=notes,
                )
            )
        return outcomes
