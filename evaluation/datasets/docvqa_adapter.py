"""DocVQA dataset adapter (WebDataset metadata & local JSONL)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional

from evaluation.datasets.base_adapter import BaseDatasetAdapter, NormalizedSample


class DocVQAAdapter(BaseDatasetAdapter):
    dataset_name = "DocVQA"
    hf_repo_id = "pixparse/docvqa-wds"
    official_url = "https://huggingface.co/datasets/pixparse/docvqa-wds"
    license = "mit"
    gated = "false"
    revision = "a09d124cfd"
    access_status = "accessible"
    available_splits = ["train", "validation"]

    def load_local_split(
        self,
        data_dir: Path,
        split: str = "validation",
        max_samples: Optional[int] = None,
    ) -> List[NormalizedSample]:
        q_file = data_dir / f"{split}.jsonl"
        if not q_file.exists():
            return []
        samples: List[NormalizedSample] = []
        for idx, line in enumerate(q_file.read_text(encoding="utf-8").splitlines()):
            if not line.strip():
                continue
            if max_samples and idx >= max_samples:
                break
            rec = json.loads(line)
            samples.append(
                NormalizedSample(
                    sample_id=f"docvqa_{split}_{rec.get('questionId', idx)}",
                    dataset=self.dataset_name,
                    split=split,
                    image_path=rec.get("image_path"),
                    questions=[{"question": rec.get("question", ""), "answers": rec.get("answers", [])}],
                )
            )
        return samples
