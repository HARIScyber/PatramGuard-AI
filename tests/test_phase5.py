"""Phase 5–8 tests: independent OCR reader, 7 verification scenarios, Wilson 95% CIs & result tags."""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

from backend.decision.decision_engine import make_field_decision
from backend.risk.risk_scoring import compute_field_risk
from backend.risk.thresholds import RiskThresholds
from backend.schemas.models import (
    DecisionStatus,
    FieldCriticality,
    RawExtractedField,
    VerificationOutcome,
)
from backend.verification.ocr_reader import OCRStatus, detect_ocr_engine, read_image_with_ocr
from evaluation.metrics import compute_metrics, wilson_ci_95
from evaluation.risk_coverage import _configure_matplotlib_cache


def test_matplotlib_cache_uses_writable_project_directory(monkeypatch):
    monkeypatch.delenv("MPLCONFIGDIR", raising=False)
    cache_dir = _configure_matplotlib_cache()
    assert cache_dir.is_dir()
    assert Path(os.environ["MPLCONFIGDIR"]) == cache_dir


def test_ocr_reader_reports_unavailable_honestly():
    status = detect_ocr_engine()
    if not status.available:
        res = read_image_with_ocr(Path("any_page.png"))
        assert res.available is False
        assert res.text == ""
        assert res.error


def test_ocr_reader_handles_missing_image_when_available(tmp_path: Path):
    with patch(
        "backend.verification.ocr_reader.detect_ocr_engine",
        return_value=OCRStatus(available=True, engine="tesseract", version="0.3.10"),
    ):
        res = read_image_with_ocr(tmp_path / "does_not_exist.png")
        assert res.available is True
        assert res.error is not None and "not found" in res.error.lower()


def test_seven_verification_scenarios():
    th = RiskThresholds(accept_risk_max=0.28, review_risk_max=0.62)
    f = RawExtractedField(field_name="total_amount", field_type="amount", value="5900.00", criticality=FieldCriticality.CRITICAL)

    # 1. Correct model & correct OCR -> ACCEPT
    v1 = VerificationOutcome(independent_value="5900.00", independent_agreement=1.0, crop_agreement=1.0, evidence_grounded=True, evidence_overlap=1.0)
    r1 = compute_field_risk(0.95, v1, FieldCriticality.CRITICAL, th)
    assert make_field_decision(f, v1, r1, th)[0] == DecisionStatus.ACCEPT

    # 2. Incorrect model & correct OCR -> SEND_FOR_REVIEW
    f_bad = RawExtractedField(field_name="total_amount", field_type="amount", value="5300.00", criticality=FieldCriticality.CRITICAL)
    v2 = VerificationOutcome(independent_value="5900.00", independent_agreement=0.5, crop_agreement=0.5, evidence_grounded=True, evidence_overlap=0.7)
    r2 = compute_field_risk(0.90, v2, FieldCriticality.CRITICAL, th)
    assert make_field_decision(f_bad, v2, r2, th)[0] == DecisionStatus.SEND_FOR_REVIEW

    # 3. Correct model & incorrect OCR -> SEND_FOR_REVIEW (safe conservative escalation)
    v3 = VerificationOutcome(independent_value="5800.00", independent_agreement=0.6, crop_agreement=1.0, evidence_grounded=True, evidence_overlap=1.0)
    r3 = compute_field_risk(0.90, v3, FieldCriticality.CRITICAL, th)
    assert make_field_decision(f, v3, r3, th)[0] == DecisionStatus.SEND_FOR_REVIEW

    # 4. Both systems make the same WRONG prediction (correlated error) -> caught by cross-field math!
    v4 = VerificationOutcome(
        independent_value="6400.00",
        independent_agreement=1.0,
        evidence_grounded=True,
        evidence_overlap=1.0,
        cross_field_valid=False,
        cross_field_errors=["Math mismatch: subtotal + tax != total"],
        shared_model=True,
        correlated_error_limitation="Shared source text layer",
    )
    r4 = compute_field_risk(0.95, v4, FieldCriticality.CRITICAL, th)
    dec4, codes4, _ = make_field_decision(
        RawExtractedField(field_name="total_amount", field_type="amount", value="6400.00", criticality=FieldCriticality.CRITICAL),
        v4, r4, th,
    )
    assert dec4 == DecisionStatus.SEND_FOR_REVIEW
    assert "CROSS_FIELD_INCONSISTENCY" in codes4

    # 5. Missing evidence -> SEND_FOR_REVIEW
    v5 = VerificationOutcome(independent_value="5900.00", independent_agreement=1.0, evidence_grounded=False, evidence_overlap=0.1)
    r5 = compute_field_risk(0.95, v5, FieldCriticality.CRITICAL, th)
    assert make_field_decision(f, v5, r5, th)[0] == DecisionStatus.SEND_FOR_REVIEW

    # 6. Low-quality image -> elevated risk / SEND_FOR_REVIEW
    v6 = VerificationOutcome(independent_value="5900.00", independent_agreement=1.0, crop_agreement=0.6, evidence_grounded=True, evidence_overlap=0.8)
    r6 = compute_field_risk(0.15, v6, FieldCriticality.CRITICAL, th)
    assert r6.image_quality_risk >= 0.80
    assert make_field_decision(f, v6, r6, th)[0] == DecisionStatus.SEND_FOR_REVIEW

    # 7. Contradictory values -> SEND_FOR_REVIEW
    v7 = VerificationOutcome(
        independent_value="5900.00",
        independent_agreement=1.0,
        evidence_grounded=True,
        evidence_overlap=1.0,
        contradiction_detected=True,
        contradiction_details=["Multiple conflicting total_amount values found"],
    )
    r7 = compute_field_risk(0.95, v7, FieldCriticality.CRITICAL, th)
    assert make_field_decision(f, v7, r7, th)[0] == DecisionStatus.SEND_FOR_REVIEW


def test_wilson_ci_95_and_metric_intervals():
    lo, hi = wilson_ci_95(24, 24)
    assert 0.8 < lo <= 1.0 and hi == 1.0
    assert wilson_ci_95(0, 0) == [0.0, 0.0]

    m = compute_metrics([
        {"decision": "ACCEPT", "is_correct": True, "raw_correct": True, "has_value": True, "ground_truth": "1", "risk_score": 0.05},
        {"decision": "SEND_FOR_REVIEW", "is_correct": False, "raw_correct": False, "has_value": True, "ground_truth": "2", "risk_score": 0.70},
    ])
    assert "accepted_answer_accuracy_ci95" in m
    assert "silent_error_rate_ci95" in m
    assert "coverage_ci95" in m


def test_ocr_engine_config_none_and_missing():
    st_none = detect_ocr_engine("none")
    assert st_none.available is False
    assert "disabled" in st_none.reason.lower()

    st_missing = detect_ocr_engine("paddleocr")
    if not st_missing.available:
        assert st_missing.engine == "paddleocr"
        assert "not installed" in st_missing.reason.lower()


def test_system_status_exposes_ocr_and_version():
    from fastapi.testclient import TestClient
    from backend.main import app

    with TestClient(app) as client:
        r = client.get("/api/v1/system/status")
        assert r.status_code == 200
        body = r.json()
        assert body["version"] == "0.2.0"
        assert "ocr" in body
        assert "configured_engine" in body["ocr"]
        assert "available" in body["ocr"]
