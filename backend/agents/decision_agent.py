"""Decision Agent: produces ACCEPT / SEND_FOR_REVIEW / ABSTAIN with full explainability & PII flags."""

from __future__ import annotations

import uuid
from typing import List

from backend.decision.decision_engine import make_field_decision
from backend.verification.labels import canonical
from backend.risk.thresholds import RiskThresholds
from backend.schemas.models import (
    EvidenceItem,
    ExecutionMode,
    RawExtractedField,
    RiskBreakdown,
    VerificationOutcome,
    VerifiedFieldResult,
)
from backend.security.privacy import detect_pii, mask_sensitive_value


class DecisionAgent:
    name = "DecisionAgent"

    def __init__(self, thresholds: RiskThresholds) -> None:
        self.thresholds = thresholds

    def decide_fields(
        self,
        fields: List[RawExtractedField],
        verifications: List[VerificationOutcome],
        risks: List[RiskBreakdown],
        model_name: str,
        is_mock_model: bool,
        execution_mode: str = ExecutionMode.HEURISTIC_TEST_ONLY.value,
        document_quarantined: bool = False,
        prompt_injection_detected: bool = False,
    ) -> List[VerifiedFieldResult]:
        results: List[VerifiedFieldResult] = []
        for field, ver, risk in zip(fields, verifications, risks):
            decision, codes, reasons = make_field_decision(
                field=field,
                verification=ver,
                risk=risk,
                thresholds=self.thresholds,
                document_quarantined=document_quarantined,
                prompt_injection_detected=prompt_injection_detected,
            )

            ver.normalized_value = canonical(field.field_name, field.value) if field.value else None
            ver.patram_value = None if is_mock_model else field.value
            ver.model_confidence = None if is_mock_model else field.model_reported_confidence
            ver.disagreement = bool(
                ver.contradiction_detected or not ver.cross_field_valid
                or (ver.ocr_agreement is not None and ver.ocr_agreement < self.thresholds.min_independent_agreement)
                or (ver.independent_value is not None and ver.independent_agreement < self.thresholds.min_independent_agreement)
                or (ver.crop_agreement is not None and ver.crop_agreement < self.thresholds.min_crop_agreement)
            )
            if ver.ocr_execution_status == "FAILED":
                ver.verification_status = "PROCESSING_ERROR"
            elif ver.disagreement:
                ver.verification_status = "CONFLICTING_EVIDENCE"
            elif not ver.evidence_grounded:
                ver.verification_status = "MISSING_EVIDENCE"
            elif decision.value == "ACCEPT":
                ver.verification_status = "VERIFIED"
            elif not ver.format_valid or decision.value == "ABSTAIN":
                ver.verification_status = "FAILED_VERIFICATION"
            else:
                ver.verification_status = "NEEDS_REVIEW"

            pii_info = detect_pii(field.value or "")
            masked = mask_sensitive_value(field.value) if pii_info["detected"] else field.value

            evidence_items: List[EvidenceItem] = []
            if field.evidence_text or field.bbox or ver.crop_image_path:
                if not ver.evidence_grounded:
                    evidence_source_type = "unverified_model_claim"
                elif ver.crop_image_path:
                    evidence_source_type = "document_text_and_crop"
                else:
                    evidence_source_type = "document_text"
                evidence_items.append(
                    EvidenceItem(
                        evidence_id=f"ev_{uuid.uuid4().hex[:12]}",
                        page_number=field.page_number,
                        source_text=field.evidence_text or "",
                        bbox=field.bbox,
                        crop_path=ver.crop_image_path,
                        source_type=evidence_source_type,
                        matched_ratio=ver.evidence_overlap,
                    )
                )

            results.append(
                VerifiedFieldResult(
                    field_id=f"fld_{uuid.uuid4().hex[:12]}",
                    field_name=field.field_name,
                    field_type=field.field_type,
                    value=field.value,
                    page_number=field.page_number,
                    criticality=field.criticality,
                    decision=decision,
                    decision_reasons=reasons,
                    decision_codes=codes,
                    evidence=evidence_items,
                    verification=ver,
                    risk=risk,
                    pii_detected=pii_info["detected"],
                    pii_types=pii_info["types"],
                    masked_value=masked,
                    model_name=model_name,
                    execution_mode=ExecutionMode(execution_mode),
                    is_mock_model=is_mock_model,
                )
            )
        return results
