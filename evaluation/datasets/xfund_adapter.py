"""XFUND multilingual form adapter (requires authenticated HF access for microsoft/xfund)."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from evaluation.datasets.base_adapter import BaseDatasetAdapter, NormalizedSample


class XFUNDAdapter(BaseDatasetAdapter):
    dataset_name = "XFUND"
    hf_repo_id = "microsoft/xfund"
    official_url = "https://huggingface.co/datasets/microsoft/xfund"
    license = "cc-by-nc-sa-4.0 (verify on official repo)"
    gated = "unknown"
    revision = ""
    access_status = "blocked_http_401"
    available_splits = []

    def load_local_split(
        self,
        data_dir: Path,
        split: str = "val",
        max_samples: Optional[int] = None,
    ) -> List[NormalizedSample]:
        if not data_dir.exists():
            return []
        return []
