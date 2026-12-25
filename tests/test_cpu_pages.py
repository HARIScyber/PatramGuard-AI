from unittest.mock import patch

import numpy as np
from PIL import Image

from backend.agents.understanding_agent import UnderstandingAgent
from backend.agents.verification_agent import VerificationAgent
from backend.config import Settings
from backend.decision.decision_engine import make_field_decision
from backend.model.mock_model import extract_with_mock_heuristic
from backend.processing.ocr_geometry import original_box, prepare
from backend.risk.risk_scoring import compute_field_risk
from backend.risk.thresholds import RiskThresholds
from backend.verification.ocr_reader import OCRLine, OCRResult


def test_rotated_coordinates_map_back_to_source():
    image = np.full((600, 300), 255, dtype=np.uint8)
    image[50:550, 40:60] = 0
    output, inverse, meta = prepare(image)
    assert meta["angle"] == 90
    h, w = output.shape
    assert np.allclose(original_box((0, 0, w, h), inverse, image.shape), (0, 0, 300, 600), atol=1)


def test_scanned_page_provenance_and_review(tmp_path):
    settings = Settings(storage_root=str(tmp_path))
    settings.ensure_storage_dirs()
    image = tmp_path / "sample.png"
    Image.new("RGB", (320, 200), "white").save(image)
    line = OCRLine("TotalAmount: 45.50", 0.92, (5, 10, 200, 40))
    result = OCRResult(line.text, "fixture", "test", True, lines=[line])
    with patch("backend.agents.understanding_agent.read_image_with_ocr", return_value=result):
        pages = UnderstandingAgent(settings).analyze_document(image, "sample")["pages"]
    field = extract_with_mock_heuristic(pages)["fields"][0]
    assert field.value == "45.50" and field.bbox.y1 == 10
    assert pages[0]["preprocessing"]["ocr"]["status"] == "EXECUTED"
    outcome = VerificationAgent(settings).verify_fields("sample", image, [field], pages)[0]
    assert outcome.ocr_shared_source and outcome.native_reader_value is None
    limits = RiskThresholds()
    risk = compute_field_risk(0.98, outcome, field.criticality, limits)
    assert make_field_decision(field, outcome, risk, limits)[0].value != "ACCEPT"
