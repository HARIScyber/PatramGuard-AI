"""Runtime regressions and an optional real CPU OCR workflow."""

import base64
import io
import threading
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.config import Settings
from backend.decision.decision_engine import make_field_decision
from backend.main import app
from backend.model.mock_model import extract_with_mock_heuristic
from backend.model.patram_client import ModelAdapterError, PatramClient
from backend.risk.risk_scoring import compute_field_risk
from backend.risk.thresholds import RiskThresholds
from backend.schemas.models import RawExtractedField, VerificationOutcome
from backend.verification.evidence_checker import check_evidence_grounding
from backend.verification.independent_reader import extract_field_value_from_text
from backend.verification.ocr_reader import OCRResult, detect_ocr_engine
from inference_service.app import create_app
from inference_service.config import InferenceServiceSettings
from inference_service.runtime import PatramRuntime
from scripts.benchmark_ocr import _measure_case, _render_case


def test_invoice_number_and_subtotal_do_not_match_label_fragments():
    text = "Invoice Number: INV-102\nSubtotal: 80.00\nTotal Amount: 90.00"
    result = extract_with_mock_heuristic([{"text": text}])
    values = {field.field_name: field.value for field in result["fields"]}
    for name, expected in (("invoice_number", "INV-102"), ("total_amount", "90.00")):
        assert values[name] == expected
        assert extract_field_value_from_text(name, text) == expected


def test_amount_must_match_even_with_high_string_similarity():
    field = RawExtractedField(field_name="total_amount", field_type="amount", value="10000.00")
    outcome = VerificationOutcome(
        independent_value="10001.00", independent_agreement=0.875, evidence_grounded=True, evidence_overlap=1.0,
    )
    thresholds = RiskThresholds()
    risk = compute_field_risk(0.99, outcome, field.criticality, thresholds)
    decision, codes, _ = make_field_decision(field, outcome, risk, thresholds)
    assert decision.value == "SEND_FOR_REVIEW"
    assert "AMOUNT_MISMATCH" in codes


def test_ocr_only_grounding_and_empty_output_policy():
    field = RawExtractedField(field_name="total_amount", field_type="amount", value="100.00")
    assert check_evidence_grounding(field, [{"page_number": 1, "text": ""}], "Total: 100.00")[0]
    outcome = VerificationOutcome(
        ocr_executed=True, ocr_execution_status="NO_OUTPUT", ocr_unavailable_policy="abstain",
    )
    thresholds = RiskThresholds()
    risk = compute_field_risk(0.99, outcome, field.criticality, thresholds)
    assert make_field_decision(field, outcome, risk, thresholds)[0].value == "ABSTAIN"


def test_benchmark_detects_second_page_failure(tmp_path):
    first = OCRResult("Total: 10", "test", "1", True)
    second = OCRResult("", "test", "1", True, "timed out", "OCR_TIMEOUT")
    with patch("scripts.benchmark_ocr.read_image_with_ocr", side_effect=[first, second]):
        result = _measure_case({"id": "pdf", "category": "multi_page", "text": "Total: 10"},
                               [tmp_path / "one", tmp_path / "two"], "auto", 1)
    assert result["status"] == "OCR_TIMEOUT"
    assert result["cer"] is None


def test_remote_configuration_is_not_proof_of_inference():
    settings = Settings(patram_mode="vllm_endpoint", patram_endpoint_url="https://example.invalid")
    client = PatramClient(settings)
    status = client.get_status()
    assert status["inference_configured"] and not status["real_patram_inference"]
    assert status["model_state"] != "MODEL_READY"
    with patch("backend.model.patram_client.httpx.Client") as http:
        connection = http.return_value.__enter__.return_value
        connection.get.return_value.json.return_value = {
            "service": {"state": "UNAVAILABLE"}, "data": [{"id": settings.patram_model_id}],
        }
        assert not client.adapter.check_endpoint_readiness()["ready"]
        connection.post.return_value.status_code = 200
        connection.post.return_value.json.return_value = {
            "model": "another-model",
            "choices": [{"message": {"content": '{"fields":[{"field_name":"test","value":"value"}]}'}}],
        }
        with pytest.raises(ModelAdapterError, match="identity"):
            client.extract([], [])


def test_service_handles_realistic_images_and_holds_slot_after_timeout(monkeypatch):
    monkeypatch.setenv("PATRAM_SERVICE_API_KEY", "local-test")
    settings = InferenceServiceSettings(inference_timeout_seconds=1)
    runtime = PatramRuntime(settings)
    release = threading.Event()
    headers = {"Authorization": "Bearer local-test"}
    buffer = io.BytesIO()
    Image.new("RGB", (160, 160), "white").save(buffer, "PNG", compress_level=0)
    url = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()
    assert len(url) > 20_000
    image = {"type": "image_url", "image_url": {"url": url}}
    parts = [{"type": "text", "text": "read"}, image]
    body = {"model": settings.model_id, "messages": [{"role": "user", "content": parts}]}
    with TestClient(create_app(settings, runtime)) as client, patch.object(runtime, "infer", side_effect=lambda *_: release.wait(5)):
        try:
            assert client.post("/v1/inference", headers=headers, json=body).status_code == 504
            assert client.post("/v1/inference", headers=headers, json=body).status_code == 429
            parts.append(image)
            assert client.post("/v1/inference", headers=headers, json=body).status_code == 422
            parts.pop()
            image["image_url"]["url"] = "data:image/png;base64,YWJj"
            assert client.post("/v1/inference", headers=headers, json=body).status_code == 422
        finally:
            release.set()


def test_real_cpu_ocr_scanned_invoice_api(tmp_path, monkeypatch):
    if not detect_ocr_engine("rapidocr_onnxruntime").available:
        pytest.skip("Install requirements-ocr.txt for the real CPU OCR test")
    from backend.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "ocr_engine", "rapidocr_onnxruntime")
    monkeypatch.setattr(settings, "patram_mode", "heuristic_test_only")
    image = _render_case({"id": "scan", "category": "clean_printed",
                          "text": "Invoice Number: INV-1001\nTotal Amount: 100.00"}, tmp_path)[0]
    with TestClient(app) as client:
        upload = client.post("/api/v1/documents/upload", files={"file": ("scan.png", image.read_bytes(), "image/png")})
        assert upload.status_code == 200
        path = "/api/v1/documents/" + upload.json()["document_id"]
        try:
            response = client.post(path + "/extract", json={"task": "invoice_extraction"})
            assert response.status_code == 200
            assert sum(step["stage"] == "page_ocr" for step in response.json()["audit_steps"]) == 1
            fields = client.get(path + "/results").json()["fields"]
            total = next(item for item in fields if item["field_name"] == "total_amount")
            assert total["value"] == "100.00" and total["decision"] != "ACCEPT"
            verification = total["verification"]
            assert verification["ocr_execution_status"] == "EXECUTED"
            assert verification["native_reader_value"] is None
            assert verification["shared_model"] and verification["evidence_grounded"]
            assert total["evidence"][0]["source_type"] == "page_ocr"
            assert total["evidence"][0]["bbox"]
        finally:
            client.delete(path)
