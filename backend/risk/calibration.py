"""Threshold calibration strictly on labelled development split (no test leakage)."""

from __future__ import annotations

from typing import Any, Dict, List


def calibrate_accept_threshold(
    dev_samples: List[Dict[str, Any]],
    target_max_silent_error_rate: float = 0.05,
    min_threshold: float = 0.05,
    max_threshold: float = 0.70,
    steps: int = 66,
) -> Dict[str, Any]:
    """Select the highest coverage accept_risk_max meeting the target silent error rate on DEV."""
    if not dev_samples:
        return {
            "accept_risk_max": 0.28,
            "review_risk_max": 0.62,
            "dev_count": 0,
            "note": "No dev samples provided; keeping default thresholds.",
        }

    total = len(dev_samples)
    best_t = 0.10
    best_cov = -1.0
    best_ser = 1.0
    sweep = []

    for i in range(steps):
        t = round(min_threshold + (max_threshold - min_threshold) * i / max(1, steps - 1), 3)
        accepted = [s for s in dev_samples if s.get("risk_score", 1.0) <= t and s.get("has_value", True)]
        silent_errors = sum(1 for s in accepted if not s.get("is_correct", False))
        cov = len(accepted) / total
        ser = silent_errors / total
        sweep.append({"threshold": t, "coverage": round(cov, 4), "silent_error_rate": round(ser, 4)})
        if ser <= target_max_silent_error_rate and cov > best_cov:
            best_t = t
            best_cov = cov
            best_ser = ser

    review_t = round(min(0.85, max(best_t + 0.25, 0.55)), 3)
    return {
        "accept_risk_max": best_t,
        "review_risk_max": review_t,
        "target_max_silent_error_rate": target_max_silent_error_rate,
        "dev_count": total,
        "dev_coverage_at_selected": round(max(0.0, best_cov), 4),
        "dev_silent_error_rate_at_selected": round(best_ser, 4),
        "sweep_points": len(sweep),
        "note": "Calibrated strictly on development split; test split untouched.",
    }
