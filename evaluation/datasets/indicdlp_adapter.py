"""IndicDLP multilingual document layout adapter (gated=auto on Hugging Face)."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from evaluation.datasets.base_adapter import BaseDatasetAdapter, NormalizedSample


class IndicDLPAdapter(BaseDatasetAdapter):
    dataset_name = "IndicDLP"
    hf_repo_id = "ai4bharat/indicdlp"
    official_url = "https://huggingface.co/datasets/ai4bharat/indicdlp"
    license = "mit"
    gated = "auto"
    revision = "7f23f6d856"
    access_status = "gated_requires_hf_token"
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
