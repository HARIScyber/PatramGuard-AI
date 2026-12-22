"""Phase 2 tests: no silent fallback, execution modes, QUARANTINED, SQLite PRAGMAs, headers, ECE/F1, report download."""

from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import text

from backend.config import Settings
from backend.database.models import get_engine, init_db
from backend.decision.decision_engine import make_field_decision
from backend.main import app
from backend.model.patram_client import ModelAdapterError, PatramClient
from backend.risk.risk_scoring import compute_field_risk
from backend.risk.thresholds import RiskThresholds
from backend.schemas.models import (
    DecisionStatus,
    ExecutionMode,
    FieldCriticality,
    RawExtractedField,
    VerificationOutcome,
)
from backend.utils.logging_utils import SanitizingLogFilter
from backend.verification.field_validator import validate_field_format
from evaluation.metrics import compute_ece, compute_metrics
import logging

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_no_silent_fallback_transformers_mode():
    s = Settings(patram_mode="transformers", hf_token="")
    client = PatramClient(s)
    assert client.adapter.execution_mode == ExecutionMode.REAL_PATRAM_TRANSFORMERS
    assert client.adapter.is_mock is False
    try:
        client.extract([], [{"page_number": 1, "text": "test"}])
        assert False, "Expected ModelAdapterError instead of silent fallback"
    except ModelAdapterError as exc:
        assert exc.error_code == "HARDWARE_OR_AUTH_BLOCKED"


def test_no_silent_fallback_vllm_mode():
    s = Settings(patram_mode="vllm_endpoint", patram_endpoint_url="")
    client = PatramClient(s)
    assert client.adapter.execution_mode == ExecutionMode.REAL_PATRAM_VLLM
    assert client.adapter.is_mock is False
    try:
        client.extract([], [{"page_number": 1, "text": "test"}])
        assert False, "Expected ModelAdapterError instead of silent fallback"
    except ModelAdapterError as exc:
        assert exc.error_code == "ENDPOINT_MISSING"


def test_auto_mode_reports_explicit_heuristic_mode():
    s = Settings(patram_mode="auto", patram_endpoint_url="", hf_token="")
    client = PatramClient(s)
    assert client.adapter.execution_mode == ExecutionMode.HEURISTIC_TEST_ONLY
    assert client.adapter.is_mock is True


def test_quarantined_decision_distinct_from_abstain():
    th = RiskThresholds()
    f = RawExtractedField(field_name="total_amount", field_type="amount", value="100.00")
    v = VerificationOutcome(independent_value="100.00", independent_agreement=1.0, evidence_grounded=True, evidence_overlap=1.0)
    r = compute_field_risk(0.95, v, FieldCriticality.HIGH, th)
    dec, codes, _ = make_field_decision(f, v, r, th, document_quarantined=True)
    assert dec == DecisionStatus.QUARANTINED
    assert dec != DecisionStatus.ABSTAIN
    assert "DOCUMENT_QUARANTINED" in codes


def test_indian_document_field_validation():
    assert validate_field_format(RawExtractedField(field_name="ifsc_code", field_type="ifsc", value="SBIN0001234"))[0] is True
    assert validate_field_format(RawExtractedField(field_name="ifsc_code", field_type="ifsc", value="BAD123"))[0] is False
    assert validate_field_format(RawExtractedField(field_name="certificate_number", field_type="id_number", value="CERT-2026-88"))[0] is True


def test_sqlite_foreign_keys_and_wal_enabled():
    init_db()
    with get_engine().connect() as conn:
        fk = conn.execute(text("PRAGMA foreign_keys;")).scalar()
        jm = conn.execute(text("PRAGMA journal_mode;")).scalar()
    assert fk == 1
    assert str(jm).lower() == "wal"


def test_security_headers_and_downloadable_json_report():
    pdf_path = PROJECT_ROOT / "datasets" / "demo" / "clean_invoice.pdf"
    with TestClient(app) as client:
        r = client.get("/api/v1/system/status")
        assert r.status_code == 200
        assert r.headers.get("x-content-type-options") == "nosniff"
        assert r.headers.get("x-frame-options") == "DENY"
        assert r.headers.get("referrer-policy") == "no-referrer"
        assert r.headers.get("cache-control") == "no-store"

        with pdf_path.open("rb") as f:
            up = client.post(
                "/api/v1/documents/upload?auto_process=true&task=invoice_extraction",
                files={"file": ("clean_invoice.pdf", f, "application/pdf")},
            )
        assert up.status_code == 200
        doc_id = up.json()["document_id"]
        assert up.json()["execution_mode"] == "heuristic_test_only"

        rep = client.get(f"/api/v1/documents/{doc_id}/report")
        assert rep.status_code == 200
        assert "attachment;" in rep.headers.get("content-disposition", "")
        assert rep.json()["schema_version"] == "2.0"
        assert rep.json()["document"]["execution_mode"] == "heuristic_test_only"

        client.delete(f"/api/v1/documents/{doc_id}")


def test_metrics_precision_recall_f1_and_ece():
    recs = [
        {"decision": "ACCEPT", "is_correct": True, "raw_correct": True, "has_value": True, "ground_truth": "10", "risk_score": 0.05},
        {"decision": "SEND_FOR_REVIEW", "is_correct": False, "raw_correct": False, "has_value": True, "ground_truth": "20", "risk_score": 0.70},
        {"decision": "ABSTAIN", "is_correct": True, "raw_correct": False, "has_value": False, "ground_truth": None, "risk_score": 0.90},
    ]
    m = compute_metrics(recs)
    assert m["precision"] == 0.5
    assert m["recall"] == 1.0
    assert m["f1_score"] == 0.6667
    assert m["silent_error_rate"] == 0.0
    ece = compute_ece(recs)
    assert 0.0 <= ece["ece"] <= 1.0


def test_sanitizing_log_filter():
    flt = SanitizingLogFilter()
    fake_tok = "hf_" + ("a" * 24)
    rec = logging.LogRecord("test", logging.INFO, "", 1, f"token={fake_tok} email=user@example.com", (), None)
    assert flt.filter(rec) is True
    assert fake_tok not in rec.msg
    assert "[REDACTED_HF_TOKEN]" in rec.msg
    assert "[REDACTED_EMAIL]" in rec.msg
