"""Composite image quality assessment for risk scoring."""

from __future__ import annotations

from typing import Any, Dict, List


def assess_page_quality(preprocess_meta: Dict[str, Any]) -> Dict[str, Any]:
    """Compute a normalized [0, 1] quality score and human-readable flags."""
    blur = float(preprocess_meta.get("blur_score_original", 0.0))
    contrast = float(preprocess_meta.get("contrast_original", 0.0))
    brightness = float(preprocess_meta.get("brightness_mean", 128.0))
    skew = abs(float(preprocess_meta.get("skew_angle_deg", 0.0)))
    width = int(preprocess_meta.get("width", 0))
    height = int(preprocess_meta.get("height", 0))

    flags: List[str] = []

    # Sharpness component
    if blur >= 180:
        sharp_score = 1.0
    elif blur >= 80:
        sharp_score = 0.78
    elif blur >= 35:
        sharp_score = 0.45
        flags.append("LOW_SHARPNESS")
    else:
        sharp_score = 0.15
        flags.append("SEVERE_BLUR")

    # Contrast component
    if contrast >= 42:
        contrast_score = 1.0
    elif contrast >= 25:
        contrast_score = 0.72
    else:
        contrast_score = 0.30
        flags.append("LOW_CONTRAST")

    # Brightness component
    if 110 <= brightness <= 250:
        bright_score = 1.0
    elif 70 <= brightness < 110:
        bright_score = 0.70
        flags.append("DARK_SCAN")
    else:
        bright_score = 0.35
        flags.append("EXTREME_EXPOSURE")

    # Resolution component
    min_dim = min(width, height)
    if min_dim >= 800:
        res_score = 1.0
    elif min_dim >= 500:
        res_score = 0.75
    else:
        res_score = 0.35
        flags.append("LOW_RESOLUTION")

    # Skew component
    if skew <= 2.0:
        skew_score = 1.0
    elif skew <= 6.0:
        skew_score = 0.75
        flags.append("MODERATE_SKEW")
    else:
        skew_score = 0.40
        flags.append("SEVERE_SKEW")

    score = (
        0.38 * sharp_score
        + 0.22 * contrast_score
        + 0.15 * bright_score
        + 0.15 * res_score
        + 0.10 * skew_score
    )
    score = round(max(0.0, min(1.0, score)), 3)

    if score >= 0.75:
        grade = "good"
    elif score >= 0.45:
        grade = "degraded"
    else:
        grade = "poor"

    return {
        "quality_score": score,
        "quality_grade": grade,
        "flags": flags,
        "components": {
            "sharpness": sharp_score,
            "contrast": contrast_score,
            "brightness": bright_score,
            "resolution": res_score,
            "skew": skew_score,
        },
    }
