"""CORD v2 receipt parsing adapter."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional

from evaluation.datasets.base_adapter import BaseDatasetAdapter, NormalizedSample


class CORDAdapter(BaseDatasetAdapter):
    dataset_name = "CORD v2"
    hf_repo_id = "naver-clova-ix/cord-v2"
    official_url = "https://huggingface.co/datasets/naver-clova-ix/cord-v2"
    license = "cc-by-4.0"
    gated = "false"
    revision = "7f0115a4b7"
    access_status = "accessible"
    available_splits = ["train", "validation", "test"]

    def load_local_split(
        self,
        data_dir: Path,
        split: str = "test",
        max_samples: Optional[int] = None,
    ) -> List[NormalizedSample]:
        gt_file = data_dir / f"{split}.jsonl"
        if not gt_file.exists():
            return []
        samples: List[NormalizedSample] = []
        for idx, line in enumerate(gt_file.read_text(encoding="utf-8").splitlines()):
            if not line.strip():
                continue
            if max_samples and idx >= max_samples:
                break
            rec = json.loads(line)
            gt = rec.get("ground_truth", {})
            if isinstance(gt, str):
                gt = json.loads(gt)
            gt_parse = gt.get("gt_parse", {}) if isinstance(gt, dict) else {}
            total = gt_parse.get("total", {}) if isinstance(gt_parse, dict) else {}
            samples.append(
                NormalizedSample(
                    sample_id=f"cord_{split}_{idx:04d}",
                    dataset=self.dataset_name,
                    split=split,
                    image_path=rec.get("image_path"),
                    fields={"total_amount": str(total.get("total_price", ""))} if total else {},
                    metadata={"raw_keys": list(gt_parse.keys()) if isinstance(gt_parse, dict) else []},
                )
            )
        return samples
