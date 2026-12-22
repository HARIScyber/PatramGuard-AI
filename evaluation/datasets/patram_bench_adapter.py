"""Patram-Bench adapter (currently HTTP 401 Unauthorized without HF approval/token)."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from evaluation.datasets.base_adapter import BaseDatasetAdapter, NormalizedSample


class PatramBenchAdapter(BaseDatasetAdapter):
    dataset_name = "Patram-Bench"
    hf_repo_id = "patrambench/patrambench"
    official_url = "https://huggingface.co/datasets/patrambench/patrambench"
    license = "verify-after-access-approval"
    gated = "true"
    revision = ""
    access_status = "blocked_http_401"
    available_splits = []

    def load_local_split(
        self,
        data_dir: Path,
        split: str = "test",
        max_samples: Optional[int] = None,
    ) -> List[NormalizedSample]:
        if not data_dir.exists():
            return []
        return []
