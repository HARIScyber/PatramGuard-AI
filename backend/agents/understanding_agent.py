"""Document Understanding Agent: renders pages, runs OpenCV preprocessing and quality scoring."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from backend.config import Settings
from backend.verification.ocr_reader import read_image_with_ocr
from backend.processing.image_preprocessing import preprocess_document_image
from backend.processing.pdf_processor import extract_image_page, extract_pdf_pages
from backend.processing.errors import invalid_document
from backend.processing.quality_assessment import assess_page_quality


class UnderstandingAgent:
    name = "UnderstandingAgent"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def analyze_document(self, file_path: Path, document_id: str) -> Dict[str, Any]:
        pages_dir = self.settings.storage_path / "pages"
        pre_dir = self.settings.storage_path / "preprocessed"

        if file_path.suffix.lower() == ".pdf":
            parsed = extract_pdf_pages(
                file_path,
                pages_dir,
                document_id,
                max_pages=self.settings.max_pdf_pages,
            )
        else:
            parsed = extract_image_page(file_path, pages_dir, document_id)

        if not parsed.pages:
            raise invalid_document("Document contains no renderable pages.")

        page_records: List[Dict[str, Any]] = []
        quality_scores: Dict[int, float] = {}
        all_hidden_snippets: List[str] = []

        for page in parsed.pages:
            pre_path = pre_dir / f"{document_id}_p{page.page_number}_enhanced.png"
            pre_meta = preprocess_document_image(page.image_path, pre_path)
            quality = assess_page_quality(pre_meta)
            quality_scores[page.page_number] = quality["quality_score"]
            all_hidden_snippets.extend(page.hidden_text_snippets)

            # Read each page once. Keep native text distinct from OCR for corroboration.
            ocr = read_image_with_ocr(
                page.image_path, self.settings.ocr_engine,
                timeout_seconds=self.settings.ocr_timeout_seconds,
                tesseract_command=self.settings.ocr_tesseract_command,
            )
            pre_meta["ocr"] = ocr.page_record(page.page_number)
            use_ocr = not page.text.strip() and bool(ocr.text.strip()) and not ocr.error
            lines = page.lines
            if use_ocr:
                lines = []
                for line in ocr.lines:
                    box = dict(zip(("x1", "y1", "x2", "y2"), line.bbox)) if line.bbox else None
                    lines.append({"text": line.text, "bbox": box, "confidence": line.confidence})
            page_records.append(
                {
                    "page_number": page.page_number,
                    "image_path": str(page.image_path),
                    "preprocessed_path": str(pre_path),
                    "width": page.width,
                    "height": page.height,
                    "text": ocr.text if use_ocr else page.text,
                    "text_source": "ocr" if use_ocr else "native",
                    "lines": lines,
                    "hidden_text_snippets": page.hidden_text_snippets,
                    "preprocessing": pre_meta,
                    "quality": quality,
                }
            )

        return {
            "document_id": document_id,
            "metadata": parsed.metadata,
            "page_count": len(page_records),
            "pages": page_records,
            "quality_scores": quality_scores,
            "all_hidden_snippets": all_hidden_snippets,
            "full_text": "\n\n".join(text for p in page_records for text in
                                   dict.fromkeys((p["text"], p["preprocessing"]["ocr"]["text"])) if text.strip()),
        }
