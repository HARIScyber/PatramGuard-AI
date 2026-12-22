"""FUNSD dataset adapter (form understanding)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional

from evaluation.datasets.base_adapter import BaseDatasetAdapter, NormalizedSample


class FUNSDAdapter(BaseDatasetAdapter):
    dataset_name = "FUNSD"
    hf_repo_id = "nielsr/funsd"
    official_url = "https://guillaumejaume.github.io/FUNSD/"
    license = "verify-original-site"
    gated = "false"
    revision = "7e7eeeedd8"
    access_status = "accessible"
    available_splits = ["train", "test"]

    def load_local_split(
        self,
        data_dir: Path,
        split: str = "test",
        max_samples: Optional[int] = None,
    ) -> List[NormalizedSample]:
        ann_dir = data_dir / split / "annotations"
        if not ann_dir.exists():
            return []
        samples: List[NormalizedSample] = []
        for idx, p in enumerate(sorted(ann_dir.glob("*.json"))):
            if max_samples and idx >= max_samples:
                break
            data = json.loads(p.read_text(encoding="utf-8"))
            form = data.get("form", [])
            fields = {
                f"item_{item.get('id', i)}_{item.get('label', 'other')}": item.get("text", "")
                for i, item in enumerate(form)
                if item.get("text")
            }
            img = data_dir / split / "images" / f"{p.stem}.png"
            samples.append(
                NormalizedSample(
                    sample_id=f"funsd_{split}_{p.stem}",
                    dataset=self.dataset_name,
                    split=split,
                    image_path=str(img) if img.exists() else None,
                    document_text="\n".join(str(v) for v in fields.values()),
                    fields=fields,
                    metadata={"source_file": p.name},
                )
            )
        return samples
