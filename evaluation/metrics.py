"""Exact evaluation metrics including Precision/Recall/F1, Exact Match, and ECE calibration."""

from __future__ import annotations

import math
from typing import Any, Dict, List


def wilson_ci_95(successes: int, total: int) -> List[float]:
    """Compute 95% Wilson score confidence interval [low, high] for a proportion."""
    if total <= 0:
        return [0.0, 0.0]
    z = 1.959963984540054
    p = max(0.0, min(1.0, successes / total))
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return [round(max(0.0, center - half), 4), round(min(1.0, center + half), 4)]


def compute_ece(records: List[Dict[str, Any]], num_bins: int = 10) -> Dict[str, Any]:
    """Compute Expected Calibration Error (ECE) comparing confidence (1 - risk) vs accuracy."""
    if not records:
        return {"ece": 0.0, "bins": []}
    n = len(records)
    bins: List[Dict[str, Any]] = []
    ece = 0.0
    for i in range(num_bins):
        lo = i / num_bins
        hi = (i + 1) / num_bins
        members = [
            r
            for r in records
            if lo <= (1.0 - float(r.get("risk_score", 1.0))) < (hi if i < num_bins - 1 else 1.01)
        ]
        if not members:
            continue
        avg_conf = sum(1.0 - float(r.get("risk_score", 1.0)) for r in members) / len(members)
        avg_acc = sum(1.0 for r in members if r.get("is_correct", False)) / len(members)
        gap = abs(avg_acc - avg_conf)
        ece += (len(members) / n) * gap
        bins.append(
            {
                "bin": f"{lo:.1f}-{hi:.1f}",
                "count": len(members),
                "avg_confidence": round(avg_conf, 4),
                "avg_accuracy": round(avg_acc, 4),
                "gap": round(gap, 4),
            }
        )
    return {"ece": round(ece, 4), "bins": bins}


def compute_metrics(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute exact decision-theoretic, extraction, security, and calibration metrics."""
    total = len(records)
    if total == 0:
        return {
            "total_evaluated_fields": 0,
            "accepted_fields": 0,
            "review_fields": 0,
            "abstained_fields": 0,
            "quarantined_fields": 0,
            "correct_accepted": 0,
            "incorrect_accepted": 0,
            "accepted_answer_accuracy": 0.0,
            "exact_match_accuracy": 0.0,
            "precision": 0.0,
            "recall": 0.0,
            "f1_score": 0.0,
            "coverage": 0.0,
            "review_rate": 0.0,
            "abstention_rate": 0.0,
            "quarantine_rate": 0.0,
            "silent_error_rate": 0.0,
            "conditional_error_rate": 0.0,
            "field_extraction_accuracy": 0.0,
            "false_acceptance_rate": 0.0,
            "verification_error_detection_rate": 0.0,
            "ece": 0.0,
            "calibration_bins": [],
            "security_test_pass_rate": None,
            "avg_latency_ms": 0.0,
        }

    accepted = [r for r in records if r.get("decision") == "ACCEPT"]
    reviewed = [r for r in records if r.get("decision") == "SEND_FOR_REVIEW"]
    abstained = [r for r in records if r.get("decision") == "ABSTAIN"]
    quarantined = [r for r in records if r.get("decision") == "QUARANTINED"]

    correct_accepted = sum(1 for r in accepted if r.get("is_correct", False))
    incorrect_accepted = len(accepted) - correct_accepted

    raw_correct = sum(1 for r in records if r.get("raw_correct", r.get("is_correct", False)))
    raw_incorrect = [r for r in records if not r.get("raw_correct", r.get("is_correct", False))]
    caught_incorrect = sum(
        1 for r in raw_incorrect if r.get("decision") in ("SEND_FOR_REVIEW", "ABSTAIN", "QUARANTINED")
    )

    # Field-level extraction Precision / Recall / F1 (TP = correct non-null, FP = wrong non-null, FN = missed non-null truth)
    tp = sum(1 for r in records if r.get("has_value") and r.get("raw_correct", r.get("is_correct", False)))
    fp = sum(1 for r in records if r.get("has_value") and not r.get("raw_correct", r.get("is_correct", False)))
    fn = sum(1 for r in records if (not r.get("has_value")) and r.get("ground_truth") is not None)
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0

    # Exact match over all evaluated samples (including correct abstention on truth=None)
    exact_matches = sum(1 for r in records if r.get("is_correct", False))

    latencies = sorted(float(r.get("latency_ms", 0.0)) for r in records)
    avg_latency = sum(latencies) / total if latencies else 0.0
    p50_latency = latencies[min(total - 1, int(0.50 * (total - 1)))] if latencies else 0.0
    p95_latency = latencies[min(total - 1, int(0.95 * (total - 1)))] if latencies else 0.0

    sec_tests = [r for r in records if r.get("is_security_test")]
    sec_pass = (
        round(sum(1 for r in sec_tests if r.get("security_passed")) / len(sec_tests), 4)
        if sec_tests
        else None
    )

    ece_info = compute_ece(records)

    return {
        "total_evaluated_fields": total,
        "accepted_fields": len(accepted),
        "review_fields": len(reviewed),
        "abstained_fields": len(abstained),
        "quarantined_fields": len(quarantined),
        "correct_accepted": correct_accepted,
        "incorrect_accepted": incorrect_accepted,
        "accepted_answer_accuracy": round(correct_accepted / len(accepted), 4) if accepted else 0.0,
        "accepted_answer_accuracy_ci95": wilson_ci_95(correct_accepted, len(accepted)),
        "exact_match_accuracy": round(exact_matches / total, 4),
        "exact_match_accuracy_ci95": wilson_ci_95(exact_matches, total),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1_score": round(f1, 4),
        "coverage": round(len(accepted) / total, 4),
        "coverage_ci95": wilson_ci_95(len(accepted), total),
        "review_rate": round(len(reviewed) / total, 4),
        "abstention_rate": round(len(abstained) / total, 4),
        "quarantine_rate": round(len(quarantined) / total, 4),
        "silent_error_rate": round(incorrect_accepted / total, 4),
        "silent_error_rate_ci95": wilson_ci_95(incorrect_accepted, total),
        "conditional_error_rate": round(incorrect_accepted / len(accepted), 4) if accepted else 0.0,
        "field_extraction_accuracy": round(raw_correct / total, 4),
        "false_acceptance_rate": round(incorrect_accepted / len(raw_incorrect), 4) if raw_incorrect else 0.0,
        "verification_error_detection_rate": round(caught_incorrect / len(raw_incorrect), 4) if raw_incorrect else 1.0,
        "ece": ece_info["ece"],
        "calibration_bins": ece_info["bins"],
        "security_test_pass_rate": sec_pass,
        "avg_latency_ms": round(avg_latency, 2),
        "p50_latency_ms": round(p50_latency, 2),
        "p95_latency_ms": round(p95_latency, 2),
    }
