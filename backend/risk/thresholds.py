"""Configurable risk and decision thresholds."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict

from backend.config import Settings
from backend.schemas.models import FieldCriticality


@dataclass
class RiskThresholds:
    accept_risk_max: float = 0.28
    review_risk_max: float = 0.62
    min_image_quality: float = 0.35
    min_independent_agreement: float = 0.80
    min_crop_agreement: float = 0.75
    min_evidence_overlap: float = 0.60
    criticality_multipliers: Dict[FieldCriticality, float] = field(
        default_factory=lambda: {
            FieldCriticality.LOW: 0.85,
            FieldCriticality.MEDIUM: 1.00,
            FieldCriticality.HIGH: 1.15,
            FieldCriticality.CRITICAL: 1.30,
        }
    )

    @classmethod
    def from_settings(cls, settings: Settings) -> "RiskThresholds":
        return cls(
            accept_risk_max=settings.accept_risk_threshold,
            review_risk_max=settings.review_risk_threshold,
            min_image_quality=settings.min_image_quality_score,
            min_independent_agreement=settings.min_independent_agreement,
            min_crop_agreement=settings.min_crop_agreement,
            min_evidence_overlap=settings.min_evidence_overlap,
        )

    def to_dict(self) -> Dict:
        return {
            "accept_risk_max": self.accept_risk_max,
            "review_risk_max": self.review_risk_max,
            "min_image_quality": self.min_image_quality,
            "min_independent_agreement": self.min_independent_agreement,
            "min_crop_agreement": self.min_crop_agreement,
            "min_evidence_overlap": self.min_evidence_overlap,
        }
