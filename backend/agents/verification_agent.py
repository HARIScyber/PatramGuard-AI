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
)
from backend.verification.field_validator import (
    is_unreadable,
    validate_cross_fields,
    validate_field_format,
)
from backend.verification.independent_reader import (
    extract_field_value_from_text,
    independent_read_field,
)
from backend.verification.labels import agreement
from backend.verification.ocr_reader import OCRResult, detect_ocr_engine, read_image_with_ocr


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
        page_by_number = {int(p["page_number"]): p for p in pages}
        native_pages = [p for p in pages if p.get("text_source") != "ocr"]
        crops_dir = self.settings.storage_path / "crops"
        ocr_status = detect_ocr_engine(self.settings.ocr_engine, self.settings.ocr_tesseract_command)
        ocr_engine_label = f"{ocr_status.engine}:{ocr_status.version}"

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
                field=field, page_texts=native_pages, primary_is_mock=primary_is_mock
            )
            ind_agree = agreement(field.field_name, field.value, ind_val) if (field.value and ind_val) else 0.0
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

            # 7. Actual independent OCR execution. OCR metadata is kept
            # separate from the native text reader so agreement is never
            # overstated when both paths share a PDF text layer.
            ocr_source_path = crop_res.get("crop_image_path") or page_img_map.get(field.page_number)
            ocr_source_kind = "field_crop" if crop_res.get("crop_image_path") else "page_image"
            page = page_by_number.get(field.page_number, {})
            shared_ocr = primary_is_mock and page.get("text_source") == "ocr"
            cached = page.get("preprocessing", {}).get("ocr")
            if cached:
                ocr_result = OCRResult.from_dict(cached)
                ocr_source_kind = "page_image"
            elif ocr_source_path:
                ocr_result = read_image_with_ocr(
                    Path(ocr_source_path),
                    self.settings.ocr_engine,
                    timeout_seconds=self.settings.ocr_timeout_seconds,
                    tesseract_command=self.settings.ocr_tesseract_command,
                )
            else:
                ocr_result = None
            ocr_value = None
            ocr_agreement = None
            ocr_status_code = "NO_SOURCE"
            ocr_error = None
            ocr_error_code = None
            ocr_available = False
            ocr_executed = False
            ocr_text = ""
            if ocr_result is not None:
                ocr_available = ocr_result.available
                ocr_error = ocr_result.error
                ocr_error_code = ocr_result.error_code or ("OCR_UNAVAILABLE" if not ocr_result.available else "OCR_FAILURE" if ocr_result.error else None)
                ocr_text = ocr_result.text[:20000]
                if not ocr_result.available:
                    ocr_status_code = "UNAVAILABLE"
                elif ocr_result.error:
                    ocr_status_code = "FAILED"
                else:
                    ocr_executed = True
                    ocr_value = extract_field_value_from_text(field.field_name, ocr_result.text)
                    if not ocr_result.text.strip():
                        ocr_status_code = "NO_OUTPUT"
                    else:
                        ocr_status_code = "EXECUTED"
                    if field.value and ocr_value:
                        ocr_agreement = agreement(field.field_name, field.value, ocr_value)
                    elif ocr_value is not None:
                        ocr_agreement = 0.0
                if ocr_status_code == "UNAVAILABLE":
                    notes.append(f"Independent OCR unavailable: {ocr_error or 'no supported engine installed.'}")
                elif ocr_status_code == "FAILED":
                    notes.append(f"Independent OCR failed: {ocr_error or 'unknown OCR failure.'}")
                elif ocr_status_code == "NO_OUTPUT":
                    notes.append("Independent OCR executed but returned no text.")

                if ocr_result.text.strip() and not ev_grounded:
                    ev_grounded, ev_overlap, ocr_evidence_notes = check_evidence_grounding(
                        field,
                        pages,
                        additional_text=ocr_result.text,
                    )
                    notes.extend(ocr_evidence_notes)

            line_confidence = None
            if ocr_executed and ocr_value:
                line_confidence = next((
                    line.confidence for line in ocr_result.lines
                    if extract_field_value_from_text(field.field_name, line.text) == ocr_value
                ), None)
            native_agreement = ind_agree
            selected_value = ind_val
            selected_method = ind_method
            selected_shared_model = shared_model
            selected_agreement = ind_agree
            if ocr_executed and ocr_value is not None:
                selected_value = ocr_value
                selected_method = f"ocr:{ocr_result.engine}"
                selected_shared_model = shared_ocr
                if shared_ocr:
                    limitation = "The heuristic and verifier use the same OCR text."
                    notes.append(limitation)
                selected_agreement = ocr_agreement or 0.0

            outcomes.append(
                VerificationOutcome(
                    ocr_line_confidence=line_confidence,
                    ocr_shared_source=shared_ocr,
                    independent_value=selected_value,
                    independent_method=selected_method,
                    native_reader_value=ind_val,
                    native_reader_method=ind_method,
                    native_reader_agreement=native_agreement,
                    verifier_model_id="deterministic:pymupdf_regex_v1",
                    verifier_model_revision="local",
                    ocr_engine=(
                        f"{ocr_result.engine}:{ocr_result.version}"
                        if ocr_result is not None
                        else ocr_engine_label
                    ),
                    ocr_engine_version=ocr_result.version if ocr_result is not None else ocr_status.version,
                    ocr_text=ocr_text,
                    ocr_value=ocr_value,
                    ocr_agreement=ocr_agreement,
                    ocr_available=ocr_available,
                    ocr_executed=ocr_executed,
                    ocr_execution_status=ocr_status_code,
                    ocr_error=ocr_error,
                    ocr_error_code=ocr_error_code,
                    ocr_source=ocr_source_kind if ocr_result is not None else None,
                    ocr_source_page=field.page_number if ocr_result is not None else None,
                    ocr_source_crop_path=str(crop_res.get("crop_image_path")) if ocr_source_kind == "field_crop" else None,
                    ocr_unavailable_policy=self.settings.ocr_unavailable_policy,
                    evidence_source=(
                        "pdf_text_spatial_clip_and_ocr"
                        if ocr_executed and document_path.suffix.lower() == ".pdf"
                        else ("raster_image_and_ocr" if ocr_executed else "pdf_text_and_spatial_clip" if document_path.suffix.lower() == ".pdf" else "raster_image_no_ocr")
                    ),
                    shared_model=selected_shared_model,
                    correlated_error_limitation=limitation if selected_shared_model else None,
                    independent_agreement=selected_agreement,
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
