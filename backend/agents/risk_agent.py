"""Risk Assessment Agent: calculates multi-factor calibrated risk per field."""

from __future__ import annotations

from typing import Dict, List

from backend.risk.risk_scoring import compute_field_risk
from backend.risk.thresholds import RiskThresholds
from backend.schemas.models import (
    RawExtractedField,
    RiskBreakdown,
    VerificationOutcome,
)


class RiskAgent:
    name = "RiskAgent"

    def __init__(self, thresholds: RiskThresholds) -> None:
        self.thresholds = thresholds

    def score_fields(
        self,
        fields: List[RawExtractedField],
        verifications: List[VerificationOutcome],
        quality_scores: Dict[int, float],
        prompt_injection_detected: bool = False,
    ) -> List[RiskBreakdown]:
        risks: List[RiskBreakdown] = []
        for field, ver in zip(fields, verifications):
            q_score = quality_scores.get(field.page_number, 0.75)
            risks.append(
                compute_field_risk(
                    image_quality_score=q_score,
                    verification=ver,
                    criticality=field.criticality,
                    thresholds=self.thresholds,
                    model_abstained=field.model_abstained,
                    prompt_injection_detected=prompt_injection_detected,
                    model_reported_confidence=field.model_reported_confidence,
                )
            )
        return risks
