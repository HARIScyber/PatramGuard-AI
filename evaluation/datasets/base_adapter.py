"""Base schema, validation, duplicate detection, and metadata interface for dataset adapters."""

from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class NormalizedSample:
    sample_id: str
    dataset: str
    split: str
    image_path: Optional[str] = None
    document_text: str = ""
    fields: Dict[str, Any] = field(default_factory=dict)
    questions: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


class BaseDatasetAdapter(ABC):
    dataset_name: str = ""
    hf_repo_id: str = ""
    official_url: str = ""
    license: str = "unknown"
    gated: str = "unknown"
    revision: str = ""
    access_status: str = "unknown"
    available_splits: List[str] = []

    def metadata(self) -> Dict[str, Any]:
        return {
            "dataset_name": self.dataset_name,
            "hf_repo_id": self.hf_repo_id,
            "official_url": self.official_url,
            "license": self.license,
            "gated": self.gated,
            "revision": self.revision,
            "access_status": self.access_status,
            "available_splits": self.available_splits,
        }

    @abstractmethod
    def load_local_split(
        self,
        data_dir: Path,
        split: str = "test",
        max_samples: Optional[int] = None,
    ) -> List[NormalizedSample]: ...

    @staticmethod
    def validate_and_deduplicate(samples: List[NormalizedSample]) -> Dict[str, Any]:
        seen_ids = set()
        seen_hashes = set()
        unique: List[NormalizedSample] = []
        dup_ids = 0
        dup_content = 0
        missing_annotations = 0

        for s in samples:
            if s.sample_id in seen_ids:
                dup_ids += 1
                continue
            sig = hashlib.sha256(
                f"{s.dataset}|{s.split}|{s.document_text}|{sorted(s.fields.items())}".encode("utf-8", errors="ignore")
            ).hexdigest()
            if sig in seen_hashes:
                dup_content += 1
                continue
            if not s.fields and not s.questions:
                missing_annotations += 1
            seen_ids.add(s.sample_id)
            seen_hashes.add(sig)
            unique.append(s)

        return {
            "total_input": len(samples),
            "unique_valid": len(unique),
            "duplicate_ids": dup_ids,
            "duplicate_content": dup_content,
            "missing_annotations": missing_annotations,
            "samples": unique,
        }
