"""Regression tests for executable, observable OCR verification."""

from __future__ import annotations

from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

from backend.decision.decision_engine import make_field_decision
from backend.agents.verification_agent import VerificationAgent
from backend.config import Settings
from backend.database.models import ExtractedFieldRecord
from backend.database.repository import serialize_field
from backend.risk.risk_scoring import compute_field_risk
from backend.risk.thresholds import RiskThresholds
from backend.schemas.models import FieldCriticality, RawExtractedField, VerificationOutcome
from backend.verification.ocr_reader import OCRResult, OCRStatus
from backend.verification.independent_reader import independent_read_field


def _run_verification(tmp_path: Path, ocr_result: OCRResult, field_value: str = "100.00"):
    page_image = tmp_path / "page.png"
    page_image.write_bytes(b"test-image")
    agent = VerificationAgent(Settings(storage_root=str(tmp_path), ocr_engine="tesseract"))
    field = RawExtractedField(
        field_name="total_amount",
        field_type="amount",
        value=field_value,
        evidence_text="Total: 100.00",
    )
    pages = [{
        "page_number": 1,
        "image_path": str(page_image),
        "text": "Total: 100.00",
        "lines": [],
    }]
    with patch(
        "backend.agents.verification_agent.detect_ocr_engine",
        return_value=OCRStatus(available=True, engine="tesseract", version="5.0"),
    ), patch(
        "backend.agents.verification_agent.read_image_with_ocr",
        return_value=ocr_result,
    ) as ocr_call, patch(
        "backend.agents.verification_agent.verify_field_crop",
        return_value={"crop_image_path": None, "crop_value": None, "crop_agreement": None, "note": "no crop"},
    ):
        outcomes = agent.verify_fields(
            document_id="doc_ocr_test",
            document_path=tmp_path / "document.png",
            fields=[field],
            pages=pages,
            primary_is_mock=False,
        )
    return outcomes[0], ocr_call


def test_ocr_success_is_executed_and_recorded(tmp_path: Path) -> None:
    outcome, ocr_call = _run_verification(
        tmp_path,
        OCRResult(text="Total: 100.00", engine="tesseract", version="5.0", available=True),
    )
    assert ocr_call.call_count == 1
    assert outcome.ocr_executed is True
    assert outcome.ocr_execution_status == "EXECUTED"
    assert outcome.ocr_value == "100.00"
    assert outcome.ocr_agreement == 1.0
    assert outcome.ocr_text == "Total: 100.00"
    assert outcome.ocr_engine_version == "5.0"
    assert outcome.ocr_source == "page_image"
    assert outcome.ocr_source_page == 1
    assert outcome.independent_method == "ocr:tesseract"
    assert outcome.shared_model is False


def test_ocr_unavailable_is_not_labelled_as_independent_ocr(tmp_path: Path) -> None:
    outcome, _ = _run_verification(
        tmp_path,
        OCRResult(text="", engine="none", version="n/a", available=False, error="engine unavailable"),
    )
    assert outcome.ocr_available is False
    assert outcome.ocr_executed is False
    assert outcome.ocr_execution_status == "UNAVAILABLE"
    assert outcome.ocr_error == "engine unavailable"
    assert outcome.independent_method == "pymupdf_independent_reader"


def test_ocr_failure_and_empty_output_are_distinguished(tmp_path: Path) -> None:
    failed, _ = _run_verification(
        tmp_path,
        OCRResult(text="", engine="tesseract", version="5.0", available=True, error="decoder failed"),
    )
    assert failed.ocr_execution_status == "FAILED"
    assert failed.ocr_executed is False
    assert failed.ocr_error_code == "OCR_FAILURE"

    empty, _ = _run_verification(
        tmp_path,
        OCRResult(text="", engine="tesseract", version="5.0", available=True),
    )
    assert empty.ocr_execution_status == "NO_OUTPUT"
    assert empty.ocr_executed is True
    assert empty.ocr_value is None


def test_ocr_disagreement_replaces_selected_independent_value(tmp_path: Path) -> None:
    outcome, _ = _run_verification(
        tmp_path,
        OCRResult(text="Total: 900.00", engine="tesseract", version="5.0", available=True),
    )
    assert outcome.ocr_value == "900.00"
    assert outcome.ocr_agreement < 1.0
    assert outcome.independent_value == "900.00"
    assert outcome.independent_method == "ocr:tesseract"


def test_ocr_unavailable_policy_escalates_or_abstains_safely() -> None:
    field = RawExtractedField(field_name="total_amount", field_type="amount", value="100.00")
    thresholds = RiskThresholds(accept_risk_max=0.28, review_risk_max=0.62)
    for policy, expected in (("review", "SEND_FOR_REVIEW"), ("abstain", "ABSTAIN")):
        verification = VerificationOutcome(
            independent_value="100.00",
            independent_agreement=1.0,
            evidence_grounded=True,
            evidence_overlap=1.0,
            ocr_execution_status="UNAVAILABLE",
            ocr_unavailable_policy=policy,
        )
        risk = compute_field_risk(0.95, verification, FieldCriticality.MEDIUM, thresholds)
        decision, codes, _ = make_field_decision(field, verification, risk, thresholds)
        assert decision.value == expected
        assert "OCR_UNAVAILABLE_SAFE_POLICY" in codes


def test_ocr_reader_reports_malformed_image_and_timeout_codes(tmp_path: Path) -> None:
    fake_pytesseract = SimpleNamespace(image_to_string=lambda *_args, **_kwargs: "")
    malformed = tmp_path / "malformed.png"
    malformed.write_bytes(b"not-an-image")
    with patch(
        "backend.verification.ocr_reader.detect_ocr_engine",
        return_value=OCRStatus(available=True, engine="tesseract", version="5.0"),
    ), patch.dict(sys.modules, {"pytesseract": fake_pytesseract}):
        from backend.verification.ocr_reader import read_image_with_ocr

        result = read_image_with_ocr(malformed, isolated=False)
    assert result.error_code == "OCR_INVALID_IMAGE"

    fake_pytesseract.image_to_string = lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("timeout exceeded"))
    valid_image = tmp_path / "valid.png"
    valid_image.write_bytes(b"valid-placeholder")
    with patch(
        "backend.verification.ocr_reader.detect_ocr_engine",
        return_value=OCRStatus(available=True, engine="tesseract", version="5.0"),
    ), patch.dict(sys.modules, {"pytesseract": fake_pytesseract}), patch(
        "PIL.Image.open", return_value=object(),
    ):
        result = read_image_with_ocr(valid_image, timeout_seconds=1, isolated=False)
    assert result.error_code == "OCR_TIMEOUT"


def test_ocr_metadata_survives_field_serialization() -> None:
    record = ExtractedFieldRecord(
        field_id="field-ocr",
        document_id="doc-ocr",
        field_name="total_amount",
        decision="SEND_FOR_REVIEW",
        verification_json=(
            '{"ocr_text":"Total: 900.00","ocr_engine":"tesseract:5.0",'
            '"ocr_execution_status":"EXECUTED","ocr_source_page":2,'
            '"ocr_source":"field_crop","ocr_agreement":0.0}'
        ),
    )
    serialized = serialize_field(record)
    assert serialized["verification"]["ocr_text"] == "Total: 900.00"
    assert serialized["verification"]["ocr_source_page"] == 2
    assert serialized["verification"]["ocr_source"] == "field_crop"


def test_native_text_reader_is_not_named_independent_when_primary_is_heuristic() -> None:
    field = RawExtractedField(field_name="total_amount", value="100.00")
    value, method, shared = independent_read_field(
        field,
        [{"page_number": 1, "text": "Total: 100.00"}],
        primary_is_mock=True,
    )
    assert value == "100.00"
    assert method == "pymupdf_native_text_shared"
    assert shared is True


def test_ocr_uses_the_field_page_and_incorrect_crop_is_recorded(tmp_path: Path) -> None:
    page_one = tmp_path / "page-1.png"
    page_two = tmp_path / "page-2.png"
    page_one.write_bytes(b"page-one")
    page_two.write_bytes(b"page-two")
    wrong_crop = tmp_path / "wrong-crop.png"
    wrong_crop.write_bytes(b"wrong-crop")
    agent = VerificationAgent(Settings(storage_root=str(tmp_path), ocr_engine="tesseract"))
    field = RawExtractedField(
        field_name="total_amount",
        field_type="amount",
        value="100.00",
        page_number=2,
        evidence_text="Total: 100.00",
    )
    with patch(
        "backend.agents.verification_agent.detect_ocr_engine",
        return_value=OCRStatus(available=True, engine="tesseract", version="5.0"),
    ), patch(
        "backend.agents.verification_agent.read_image_with_ocr",
        return_value=OCRResult(text="Total: 900.00", engine="tesseract", version="5.0", available=True),
    ) as ocr_call, patch(
        "backend.agents.verification_agent.verify_field_crop",
        return_value={"crop_image_path": str(wrong_crop), "crop_value": "900.00", "crop_agreement": 0.0, "note": "crop mismatch"},
    ):
        outcome = agent.verify_fields(
            document_id="doc-pages",
            document_path=tmp_path / "document.pdf",
            fields=[field],
            pages=[
                {"page_number": 1, "image_path": str(page_one), "text": "Total: 50.00", "lines": []},
                {"page_number": 2, "image_path": str(page_two), "text": "Total: 100.00", "lines": []},
            ],
            primary_is_mock=False,
        )[0]
    assert Path(ocr_call.call_args.args[0]) == wrong_crop
    assert outcome.ocr_source_page == 2
    assert outcome.ocr_source_crop_path == str(wrong_crop)
    assert outcome.ocr_agreement is not None and outcome.ocr_agreement < 1.0
