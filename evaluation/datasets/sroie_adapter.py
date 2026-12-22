"""ICDAR 2019 SROIE receipt extraction adapter."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional

from evaluation.datasets.base_adapter import BaseDatasetAdapter, NormalizedSample


class SROIEAdapter(BaseDatasetAdapter):
    dataset_name = "SROIE"
    hf_repo_id = "jsdnrs/ICDAR2019-SROIE"
    official_url = "https://huggingface.co/datasets/jsdnrs/ICDAR2019-SROIE"
    license = "cc-by-4.0"
    gated = "false"
    revision = "bffe40c267"
    access_status = "accessible"
    available_splits = ["train", "test"]

    def load_local_split(
        self,
        data_dir: Path,
        split: str = "test",
        max_samples: Optional[int] = None,
    ) -> List[NormalizedSample]:
        entities_dir = data_dir / split / "entities"
        if not entities_dir.exists():
            return []
        samples: List[NormalizedSample] = []
        for idx, p in enumerate(sorted(entities_dir.glob("*.txt"))):
            if max_samples and idx >= max_samples:
                break
            fields = json.loads(p.read_text(encoding="utf-8"))
            img = data_dir / split / "img" / f"{p.stem}.jpg"
            samples.append(
                NormalizedSample(
                    sample_id=f"sroie_{split}_{p.stem}",
                    dataset=self.dataset_name,
                    split=split,
                    image_path=str(img) if img.exists() else None,
                    fields={k: str(v) for k, v in fields.items()},
                    metadata={"source_file": p.name},
                )
            )
        return samples
