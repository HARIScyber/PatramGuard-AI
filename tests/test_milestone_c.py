"""Milestone C regression tests; real engine/model tests stay explicitly labelled."""

from __future__ import annotations

import subprocess
import sys
import time
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

import pytest

from backend.config import Settings
from backend.decision.decision_engine import make_field_decision
from backend.model.inference import InvalidModelResponseError, parse_patram_json_response_strict
from backend.model.patram_client import ModelAdapterError, TransformersPatramAdapter, VLLMEndpointAdapter
from backend.risk.thresholds import RiskThresholds
from backend.schemas.models import FieldCriticality, RawExtractedField, RiskBreakdown, VerificationOutcome
from backend.verification.evidence_checker import check_evidence_grounding
from backend.verification.ocr_reader import OCRStatus, _run_terminable_process, read_image_with_ocr


def test_ocr_worker_timeout_is_hard_and_returns_control() -> None:
    started = time.perf_counter()
    with pytest.raises(TimeoutError, match="hard execution timeout"):
        _run_terminable_process([sys.executable, "-c", "import time; time.sleep(2)"], 0.2)
    assert time.perf_counter() - started < 1.5


def test_ocr_worker_crash_is_structured(tmp_path: Path) -> None:
    image_path = tmp_path / "sample.png"
    image_path.write_bytes(b"sample")
    completed = subprocess.CompletedProcess([], 9, "", "worker crashed")
    with patch("backend.verification.ocr_reader.detect_ocr_engine", return_value=OCRStatus(True, "tesseract", "5.0")), patch(
        "backend.verification.ocr_reader._run_terminable_process", return_value=completed
    ):
        result = read_image_with_ocr(image_path, isolated=True)
    assert result.error_code == "OCR_WORKER_CRASH"
    assert result.available is True


def test_real_model_parser_rejects_malformed_and_unexpected_responses() -> None:
    with pytest.raises(InvalidModelResponseError):
        parse_patram_json_response_strict("not json")
    with pytest.raises(InvalidModelResponseError):
        parse_patram_json_response_strict('{"fields": []}')
    with pytest.raises(InvalidModelResponseError):
        parse_patram_json_response_strict('{"fields": [{"field_name": "total", "value": "1", "unexpected": true}]}')
    fields = parse_patram_json_response_strict(
        '{"fields": [{"field_name": "total_amount", "value": "100.00", "evidence_text": "Total: 100.00", "model_reported_confidence": 0.9}]}'
    )
    assert fields[0].value == "100.00"


def test_vllm_missing_endpoint_reports_model_unavailable_state() -> None:
    adapter = VLLMEndpointAdapter(Settings(patram_mode="vllm_endpoint", patram_endpoint_url=""))
    with pytest.raises(ModelAdapterError) as error:
        adapter.extract([], [{"page_number": 1, "text": "Total: 100"}])
    assert error.value.model_state == "MODEL_UNAVAILABLE"


def test_local_patram_worker_timeout_is_hard_and_structured() -> None:
    adapter = TransformersPatramAdapter(Settings(patram_mode="transformers", patram_local_timeout_seconds=1))
    with patch(
        "backend.model.patram_client.inspect_patram_readiness",
        return_value=SimpleNamespace(can_run_local_bf16=True),
    ), patch(
        "backend.model.patram_client.subprocess.run",
        side_effect=subprocess.TimeoutExpired([sys.executable, "-m", "backend.model.patram_worker"], 1),
    ):
        with pytest.raises(ModelAdapterError) as error:
            adapter.extract([], [{"page_number": 1, "text": "Total: 100"}])
    assert error.value.error_code == "INFERENCE_TIMEOUT"
    assert error.value.model_state == "INFERENCE_TIMEOUT"


def test_local_patram_worker_crash_is_structured() -> None:
    adapter = TransformersPatramAdapter(Settings(patram_mode="transformers"))
    completed = subprocess.CompletedProcess(
        [],
        3,
        '{"error_code":"MODEL_WORKER_CRASH","details":{"exception":"RuntimeError"},"model_state":"MODEL_FAILED"}',
        "",
    )
    with patch(
        "backend.model.patram_client.inspect_patram_readiness",
        return_value=SimpleNamespace(can_run_local_bf16=True),
    ), patch("backend.model.patram_client.subprocess.run", return_value=completed):
        with pytest.raises(ModelAdapterError) as error:
            adapter.extract([], [{"page_number": 1, "text": "Total: 100"}])
    assert error.value.error_code == "MODEL_WORKER_CRASH"
    assert error.value.model_state == "MODEL_FAILED"


def test_model_supplied_evidence_snippet_cannot_ground_hallucinated_value() -> None:
    field = RawExtractedField(
        field_name="total_amount",
        field_type="amount",
        value="999.00",
        evidence_text="Total: 999.00",
        page_number=1,
    )
    grounded, overlap, notes = check_evidence_grounding(
        field,
        [{"page_number": 1, "text": "Invoice Number: INV-1\nTotal: 100.00"}],
    )
    assert grounded is False
    assert overlap < 0.8
    assert any("not trusted" in note for note in notes)


def test_low_model_confidence_forces_review() -> None:
    field = RawExtractedField(field_name="total_amount", field_type="amount", value="100.00", model_reported_confidence=0.2)
    verification = VerificationOutcome(
        independent_value="100.00",
        independent_agreement=1.0,
        evidence_grounded=True,
        evidence_overlap=1.0,
        ocr_execution_status="EXECUTED",
        ocr_executed=True,
        ocr_value="100.00",
        ocr_agreement=1.0,
    )
    risk = RiskBreakdown(
        overall_risk=0.05,
        image_quality_risk=0.0,
        disagreement_risk=0.0,
        crop_risk=0.0,
        evidence_risk=0.0,
        validation_risk=0.0,
        security_risk=0.0,
        confusable_risk=0.0,
        risk_factors=[],
    )
    decision, codes, _ = make_field_decision(field, verification, risk, RiskThresholds(0.28, 0.62))
    assert decision.value == "SEND_FOR_REVIEW"
    assert "LOW_MODEL_CONFIDENCE" in codes
