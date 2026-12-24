"""Risk-aware field decision engine: ACCEPT / SEND_FOR_REVIEW / ABSTAIN."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import List, Tuple

from backend.risk.thresholds import RiskThresholds
from backend.schemas.models import (
    DecisionStatus,
    RawExtractedField,
    RiskBreakdown,
    VerificationOutcome,
)


def _amount_mismatch(value: str, readings: List[str | None]) -> bool:
    try:
        expected = Decimal(value.replace(",", ""))
        return any(Decimal(reading.replace(",", "")) != expected for reading in readings if reading)
    except InvalidOperation:
        return True


def make_field_decision(
    field: RawExtractedField,
    verification: VerificationOutcome,
    risk: RiskBreakdown,
    thresholds: RiskThresholds,
    document_quarantined: bool = False,
    prompt_injection_detected: bool = False,
) -> Tuple[DecisionStatus, List[str], List[str]]:
    """Assign ACCEPT, SEND_FOR_REVIEW, or ABSTAIN with transparent reason codes."""
    codes: List[str] = []
    reasons: List[str] = []

    if document_quarantined:
        return (
            DecisionStatus.QUARANTINED,
            ["DOCUMENT_QUARANTINED"],
            ["Document was quarantined by security policy; automatic extraction acceptance is blocked (distinct from ordinary abstention)."],
        )

    if field.model_abstained or field.value is None or verification.unreadable_detected:
        codes.append("MODEL_ABSTAINED_OR_UNREADABLE")
        reasons.append("Value is missing, unreadable, or the model explicitly abstained.")
        return DecisionStatus.ABSTAIN, codes, reasons

    if (
        verification.ocr_execution_status in {"UNAVAILABLE", "FAILED", "NO_OUTPUT", "NO_SOURCE"}
        and verification.ocr_unavailable_policy in {"review", "abstain"}
    ):
        code = "OCR_UNAVAILABLE_SAFE_POLICY"
        reason = (
            f"Independent OCR status is {verification.ocr_execution_status}; "
            f"configured safe policy is {verification.ocr_unavailable_policy}."
        )
        if verification.ocr_unavailable_policy == "abstain":
            return DecisionStatus.ABSTAIN, [code], [reason]
        codes.append(code)
        reasons.append(reason)

    if risk.overall_risk > thresholds.review_risk_max:
        codes.append("RISK_ABOVE_ABSTAIN_THRESHOLD")
        reasons.append(
            f"Calibrated risk ({risk.overall_risk:.2f}) exceeds review ceiling ({thresholds.review_risk_max:.2f})."
        )
        return DecisionStatus.ABSTAIN, codes, reasons

    # Mandatory SEND_FOR_REVIEW triggers (never silently accept!)
    if prompt_injection_detected:
        codes.append("PROMPT_INJECTION_DETECTED")
        reasons.append("Prompt-injection indicators detected; human review required.")
    if not verification.format_valid:
        codes.append("FORMAT_VALIDATION_FAILED")
        reasons.append("; ".join(verification.format_errors) or "Field format validation failed.")
    if not verification.cross_field_valid:
        codes.append("CROSS_FIELD_INCONSISTENCY")
        reasons.append("; ".join(verification.cross_field_errors) or "Cross-field math/date inconsistency.")
    if verification.contradiction_detected:
        codes.append("CONTRADICTORY_EVIDENCE")
        reasons.append("; ".join(verification.contradiction_details) or "Conflicting values exist in document.")
    if not verification.evidence_grounded:
        codes.append("MISSING_OR_WEAK_EVIDENCE")
        reasons.append(f"Insufficient evidence grounding (overlap={verification.evidence_overlap:.2f}).")
    if verification.confusable_chars_detected:
        codes.append("CONFUSABLE_CHARACTERS")
        reasons.append("; ".join(verification.confusable_details))
    if field.model_reported_confidence is not None and field.model_reported_confidence < 0.5:
        codes.append("LOW_MODEL_CONFIDENCE")
        reasons.append(f"Model-reported confidence ({field.model_reported_confidence:.2f}) is below the automatic-acceptance floor.")
    if verification.independent_value is not None and verification.independent_agreement < thresholds.min_independent_agreement:
        codes.append("VERIFICATION_DISAGREEMENT")
        reasons.append(
            f"Independent reader disagreed (agreement={verification.independent_agreement:.2f} < {thresholds.min_independent_agreement:.2f})."
        )
    if (field.field_type == "amount" or field.field_name in {"subtotal", "total_amount", "tax_amount"}) and _amount_mismatch(
        field.value, [verification.native_reader_value, verification.independent_value, verification.ocr_value]
    ):
        codes.append("AMOUNT_MISMATCH")
        reasons.append("The numerical amount differs from a document reading or could not be compared exactly.")
    if verification.shared_model and verification.ocr_executed:
        codes.append("SHARED_OCR_SOURCE")
        reasons.append("Extraction and verification share a reading; independent confirmation is required.")
    if verification.ocr_executed and verification.ocr_value is None:
        codes.append("OCR_FIELD_NOT_LOCATED")
        reasons.append("Independent OCR executed but could not locate the requested field.")
    if verification.ocr_executed and verification.ocr_agreement is not None and verification.ocr_agreement < thresholds.min_independent_agreement:
        codes.append("OCR_DISAGREEMENT")
        reasons.append(
            f"OCR disagreed with the extracted value (agreement={verification.ocr_agreement:.2f} < {thresholds.min_independent_agreement:.2f})."
        )
    if verification.crop_agreement is not None and verification.crop_agreement < thresholds.min_crop_agreement:
        codes.append("CROP_VERIFICATION_MISMATCH")
        reasons.append(
            f"Crop re-read mismatch (agreement={verification.crop_agreement:.2f} < {thresholds.min_crop_agreement:.2f})."
        )
    if risk.overall_risk > thresholds.accept_risk_max:
        codes.append("RISK_ABOVE_ACCEPT_THRESHOLD")
        reasons.append(
            f"Calibrated risk ({risk.overall_risk:.2f}) exceeds accept threshold ({thresholds.accept_risk_max:.2f})."
        )

    if codes:
        return DecisionStatus.SEND_FOR_REVIEW, codes, reasons

    return (
        DecisionStatus.ACCEPT,
        ["VERIFIED_LOW_RISK"],
        [
            f"Evidence grounded ({verification.evidence_overlap:.2f}), validation passed, "
            f"and calibrated risk ({risk.overall_risk:.2f}) is within threshold ({thresholds.accept_risk_max:.2f})."
        ],
    )
