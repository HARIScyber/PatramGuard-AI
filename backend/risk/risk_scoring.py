"""Multi-factor field-level risk scoring (never relies solely on model confidence)."""

from __future__ import annotations

from typing import List

from backend.risk.thresholds import RiskThresholds
from backend.schemas.models import (
    FieldCriticality,
    RiskBreakdown,
    VerificationOutcome,
)


def compute_field_risk(
    image_quality_score: float,
    verification: VerificationOutcome,
    criticality: FieldCriticality,
    thresholds: RiskThresholds,
    model_abstained: bool = False,
    prompt_injection_detected: bool = False,
    model_reported_confidence: float | None = None,
) -> RiskBreakdown:
    """Compute a bounded [0, 1] calibrated risk score with factor explanations."""
    factors: List[str] = []

    # 1. Image quality risk
    q = max(0.0, min(1.0, image_quality_score))
    image_risk = round(1.0 - q, 3)
    if q < thresholds.min_image_quality:
        factors.append(f"Poor image quality ({q:.2f} < {thresholds.min_image_quality:.2f})")

    # 2. Extraction vs independent reading disagreement risk
    if model_abstained or verification.unreadable_detected:
        disagreement_risk = 1.0
        factors.append("Model abstained or field marked unreadable")
    elif verification.independent_value is None:
        disagreement_risk = 0.55 if not verification.evidence_grounded else 0.35
        factors.append("Independent reader could not locate field value")
    else:
        disagreement_risk = round(1.0 - verification.independent_agreement, 3)
        if verification.independent_agreement < thresholds.min_independent_agreement:
            factors.append(
                f"Low independent agreement ({verification.independent_agreement:.2f})"
            )

    if verification.ocr_executed:
        if verification.ocr_value is None or verification.ocr_agreement is None:
            disagreement_risk = max(disagreement_risk, 0.75)
            factors.append("OCR executed but could not produce a comparable field value")
        elif verification.ocr_agreement < thresholds.min_independent_agreement:
            disagreement_risk = max(disagreement_risk, round(1.0 - verification.ocr_agreement, 3))
            factors.append(f"OCR disagreement ({verification.ocr_agreement:.2f})")
    elif verification.ocr_execution_status in {"UNAVAILABLE", "FAILED", "NO_OUTPUT", "NO_SOURCE"} and verification.ocr_unavailable_policy in {"review", "abstain"}:
        disagreement_risk = max(disagreement_risk, 0.75)
        factors.append(f"OCR unavailable under safe policy ({verification.ocr_execution_status})")

    # 3. Crop verification risk
    if verification.crop_agreement is None:
        crop_risk = 0.25  # Mild uncertainty when bbox/crop unavailable
    else:
        crop_risk = round(1.0 - verification.crop_agreement, 3)
        if verification.crop_agreement < thresholds.min_crop_agreement:
            factors.append(f"Crop re-read mismatch ({verification.crop_agreement:.2f})")

    # 4. Evidence grounding risk
    if verification.evidence_grounded:
        evidence_risk = round(1.0 - verification.evidence_overlap, 3)
    else:
        evidence_risk = 0.90
        factors.append("Missing or weak source evidence grounding")

    # 5. Format & cross-field validation risk
    validation_risk = 0.0
    if not verification.format_valid:
        validation_risk += 0.65
        factors.append("Format validation failed")
    if not verification.cross_field_valid:
        validation_risk += 0.75
        factors.append("Cross-field consistency check failed")
    if verification.contradiction_detected:
        validation_risk += 0.80
        factors.append("Conflicting values detected in document")
    validation_risk = round(min(1.0, validation_risk), 3)

    # 6. Confusable character risk
    confusable_risk = 0.45 if verification.confusable_chars_detected else 0.0
    if verification.confusable_chars_detected:
        factors.append("Visually confusable characters detected")

    # 7. Prompt injection / security suspicion risk
    security_risk = 0.55 if prompt_injection_detected else 0.0
    if prompt_injection_detected:
        factors.append("Prompt-injection indicator detected in document")

    # Weighted linear risk score (model self-confidence only plays a tiny 5% tie-breaker role)
    raw_risk = (
        0.16 * image_risk
        + 0.24 * disagreement_risk
        + 0.14 * crop_risk
        + 0.18 * evidence_risk
        + 0.18 * validation_risk
        + 0.05 * confusable_risk
        + 0.05 * security_risk
    )
    if model_reported_confidence is not None and model_reported_confidence < 0.5:
        raw_risk += 0.06 * (0.5 - model_reported_confidence)

    # Criticality multiplier gently raises risk bar on high-impact fields
    mult = thresholds.criticality_multipliers.get(criticality, 1.0)
    # Apply dampened scaling so a spotless critical field (risk~0.04) remains ACCEPTable
    adjusted = raw_risk * mult
    if not verification.format_valid or not verification.cross_field_valid or verification.contradiction_detected:
        adjusted = max(adjusted, 0.50)
    if prompt_injection_detected:
        adjusted = max(adjusted, 0.45)
    if model_abstained or verification.unreadable_detected:
        adjusted = max(adjusted, 0.85)

    overall = round(max(0.0, min(1.0, adjusted)), 3)

    return RiskBreakdown(
        overall_risk=overall,
        image_quality_risk=image_risk,
        disagreement_risk=disagreement_risk,
        crop_risk=crop_risk,
        evidence_risk=evidence_risk,
        validation_risk=validation_risk,
        security_risk=security_risk,
        confusable_risk=confusable_risk,
        criticality_multiplier=mult,
        risk_factors=factors,
    )
