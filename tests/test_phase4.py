"""Phase 4 tests: readiness endpoint, vLLM image validation, and verification provenance."""

from pathlib import Path

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import app
from backend.model.patram_client import ModelAdapterError, VLLMEndpointAdapter
from backend.schemas.models import RawExtractedField, VerificationOutcome


def test_system_readiness_endpoint_reports_blocked_honestly():
    with TestClient(app) as client:
        r = client.get("/api/v1/system/readiness")
        assert r.status_code == 200
        body = r.json()
        assert body["real_patram_inference"] is False
        assert body["verdict"] == "BLOCKED"
        assert len(body["blocker_reasons"]) > 0


def test_vllm_rejects_missing_image_input():
    settings = Settings(patram_mode="vllm_endpoint", patram_endpoint_url="http://gpu-host:8001")
    adapter = VLLMEndpointAdapter(settings)
    try:
        adapter.extract([Path("nonexistent_image.png")], [{"page_number": 1, "text": "Total: 50"}])
        assert False, "Expected INVALID_IMAGE_INPUT"
    except ModelAdapterError as exc:
        assert exc.error_code == "INVALID_IMAGE_INPUT"
        assert exc.retryable is False


def test_verification_outcome_tracks_provenance():
    v = VerificationOutcome(
        independent_value="500.00",
        independent_method="pymupdf_independent_reader",
        verifier_model_id="deterministic:pymupdf_regex_v1",
        verifier_model_revision="local",
        ocr_engine="pymupdf_native_text",
        evidence_source="pdf_text_and_spatial_clip",
        shared_model=True,
        correlated_error_limitation="Shared PyMuPDF text layer in heuristic mode.",
        independent_agreement=1.0,
    )
    assert v.shared_model is True
    assert v.verifier_model_id == "deterministic:pymupdf_regex_v1"
    assert v.correlated_error_limitation is not None
