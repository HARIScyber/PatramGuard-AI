"""Unit tests for file ingestion, PDF processing, image preprocessing, and quality scoring."""

from pathlib import Path

import cv2
import numpy as np
import pytest

from backend.config import get_settings
from backend.processing.image_preprocessing import (
    compute_blur_score,
    crop_and_enhance_region,
    estimate_skew_angle,
    preprocess_document_image,
)
from backend.processing.ingestion import sanitize_filename, validate_upload
from backend.processing.pdf_processor import TupleResult, extract_image_page, extract_pdf_pages
from backend.processing.errors import DocumentProcessingError
from backend.agents.understanding_agent import UnderstandingAgent
from backend.config import Settings
from backend.processing.quality_assessment import assess_page_quality

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_file_validation_rejects_empty_and_bad_magic():
    settings = get_settings()
    assert not validate_upload("empty.pdf", b"", settings).valid
    assert not validate_upload("fake.pdf", b"not a pdf header", settings).valid
    assert not validate_upload("malware.pdf.exe", b"%PDF-1.4\n%%EOF", settings).valid
    assert not validate_upload("mismatch.png", b"%PDF-1.4\n%%EOF", settings).valid


def test_file_validation_detects_pdf_javascript():
    settings = get_settings()
    data = b"%PDF-1.4\n<< /OpenAction << /S /JavaScript /JS (app.alert(1)) >> >>\n%%EOF"
    res = validate_upload("js.pdf", data, settings)
    assert res.valid
    assert "PDF_JAVASCRIPT" in res.pdf_flags
    assert "PDF_OPEN_ACTION" in res.pdf_flags


def test_sanitize_filename():
    assert sanitize_filename("../../etc/passwd") == "passwd"
    assert sanitize_filename("my invoice (1).pdf") == "my_invoice__1_.pdf"


def test_pdf_ingestion_and_preprocessing(tmp_path: Path):
    pdf = PROJECT_ROOT / "datasets" / "demo" / "clean_invoice.pdf"
    assert pdf.exists()
    out = extract_pdf_pages(pdf, tmp_path / "pages", "doc_test_pdf")
    assert len(out.pages) == 1
    assert "INV-2026-0412" in out.pages[0].text
    assert len(out.pages[0].lines) >= 5

    pre = preprocess_document_image(out.pages[0].image_path, tmp_path / "pre.png")
    assert Path(pre["preprocessed_path"]).exists()
    q = assess_page_quality(pre)
    assert 0.0 <= q["quality_score"] <= 1.0
    assert q["quality_grade"] in ("good", "degraded", "poor")

    crop = crop_and_enhance_region(out.pages[0].image_path, (20, 40, 300, 120), tmp_path / "crop.png")
    assert crop is not None and crop.exists()


def test_image_blur_detection_and_skew():
    sharp = np.full((300, 400), 255, dtype=np.uint8)
    cv2.putText(sharp, "INVOICE 12345", (30, 150), cv2.FONT_HERSHEY_SIMPLEX, 1.3, 0, 3)
    blurred = cv2.GaussianBlur(sharp, (21, 21), 8)
    assert compute_blur_score(sharp) > compute_blur_score(blurred)
    skew = estimate_skew_angle(sharp)
    assert abs(skew) < 10.0


def test_raster_image_ingestion(tmp_path: Path):
    img = PROJECT_ROOT / "datasets" / "demo" / "blurred_receipt_scan.png"
    res = extract_image_page(img, tmp_path / "pages", "doc_img")
    assert len(res.pages) == 1
    assert res.pages[0].width > 0


def test_empty_pdf_is_a_structured_invalid_document(tmp_path: Path) -> None:
    pdf_path = tmp_path / "empty.pdf"
    pdf_path.write_bytes(b"%PDF-1.4\n%%EOF")
    with pytest.raises(DocumentProcessingError) as error, pytest.MonkeyPatch.context() as patcher:
        patcher.setattr(
            "backend.agents.understanding_agent.extract_pdf_pages",
            lambda *_args, **_kwargs: TupleResult(pages=[], metadata={}),
        )
        UnderstandingAgent(Settings(storage_root=str(tmp_path))).analyze_document(pdf_path, "doc_empty_pdf")
    assert error.value.error_code == "INVALID_DOCUMENT"
