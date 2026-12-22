"""Extraction Agent: invokes Patram 1.5 adapter behind untrusted-data isolation."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.model.patram_client import PatramClient
from backend.schemas.models import ExtractionTask


class ExtractionAgent:
    name = "ExtractionAgent"

    def __init__(self, patram_client: PatramClient) -> None:
        self.patram_client = patram_client

    def extract(
        self,
        image_paths: List[Path],
        page_texts: List[Dict[str, Any]],
        task: ExtractionTask = ExtractionTask.GENERAL,
        question: Optional[str] = None,
        requested_fields: Optional[List[str]] = None,
        quality_scores: Optional[Dict[int, float]] = None,
    ) -> Dict[str, Any]:
        return self.patram_client.extract(
            image_paths=image_paths,
            page_texts=page_texts,
            task=task,
            question=question,
            requested_fields=requested_fields,
            quality_scores=quality_scores,
        )
