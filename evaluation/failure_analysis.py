"""Failure analysis categorizer for PatramGuard AI evaluations."""

from __future__ import annotations

from collections import Counter
from typing import Any, Dict, List


def analyze_failures(e5_records: List[Dict[str, Any]]) -> Dict[str, Any]:
    silent_errors = [r for r in e5_records if r.get("decision") == "ACCEPT" and not r.get("is_correct", False)]
    false_reviews = [r for r in e5_records if r.get("decision") == "SEND_FOR_REVIEW" and r.get("is_correct", False)]
    caught_errors = [
        r for r in e5_records
        if r.get("decision") in ("SEND_FOR_REVIEW", "ABSTAIN") and not r.get("is_correct", False)
    ]
    abstentions = [r for r in e5_records if r.get("decision") == "ABSTAIN"]

    silent_by_category = Counter(r.get("category", "unknown") for r in silent_errors)
    caught_by_category = Counter(r.get("category", "unknown") for r in caught_errors)
    false_review_by_category = Counter(r.get("category", "unknown") for r in false_reviews)
    reason_counts = Counter(code for r in e5_records for code in r.get("decision_codes", []))

    return {
        "silent_error_count": len(silent_errors),
        "caught_error_count": len(caught_errors),
        "false_review_count": len(false_reviews),
        "abstention_count": len(abstentions),
        "silent_errors_by_category": dict(silent_by_category),
        "caught_errors_by_category": dict(caught_by_category),
        "false_reviews_by_category": dict(false_review_by_category),
        "top_decision_codes": dict(reason_counts.most_common(12)),
        "sample_silent_errors": silent_errors[:10],
        "sample_caught_errors": caught_errors[:10],
    }
