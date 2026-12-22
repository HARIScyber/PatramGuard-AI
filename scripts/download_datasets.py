"""Inspect public benchmark dataset metadata & licenses without blind bulk downloads."""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATASETS = [
    {"id": "patrambench/patrambench", "name": "Patram-Bench", "url": "https://huggingface.co/datasets/patrambench/patrambench", "hf_api": "https://huggingface.co/api/datasets/patrambench/patrambench"},
    {"id": "jsdnrs/ICDAR2019-SROIE", "name": "SROIE", "url": "https://huggingface.co/datasets/jsdnrs/ICDAR2019-SROIE", "hf_api": "https://huggingface.co/api/datasets/jsdnrs/ICDAR2019-SROIE"},
    {"id": "pixparse/docvqa-wds", "name": "DocVQA", "url": "https://huggingface.co/datasets/pixparse/docvqa-wds", "hf_api": "https://huggingface.co/api/datasets/pixparse/docvqa-wds"},
    {"id": "ai4bharat/indicdlp", "name": "IndicDLP", "url": "https://huggingface.co/datasets/ai4bharat/indicdlp", "hf_api": "https://huggingface.co/api/datasets/ai4bharat/indicdlp"},
    {"id": "naver-clova-ix/cord-v2", "name": "CORD v2", "url": "https://huggingface.co/datasets/naver-clova-ix/cord-v2", "hf_api": "https://huggingface.co/api/datasets/naver-clova-ix/cord-v2"},
    {"id": "nielsr/funsd", "name": "FUNSD", "url": "https://guillaumejaume.github.io/FUNSD/", "hf_api": "https://huggingface.co/api/datasets/nielsr/funsd"},
]


def inspect_all() -> dict:
    report = {"datasets": []}
    for ds in DATASETS:
        entry = {"name": ds["name"], "id": ds["id"], "url": ds["url"], "status": "unknown"}
        try:
            if not ds["hf_api"].startswith("https://huggingface.co/"):
                raise ValueError(f"Disallowed URL scheme/host: {ds['hf_api']}")
            req = urllib.request.Request(ds["hf_api"], headers={"User-Agent": "PatramGuard-AI/0.1"})
            with urllib.request.urlopen(req, timeout=10) as r:  # nosec B310
                data = json.loads(r.read().decode("utf-8"))
                entry.update(
                    {
                        "status": "accessible",
                        "gated": data.get("gated"),
                        "private": data.get("private"),
                        "license": (data.get("cardData") or {}).get("license"),
                        "sha": data.get("sha"),
                    }
                )
        except Exception as exc:
            entry.update({"status": "blocked_or_error", "error": str(exc)})
        report["datasets"].append(entry)

    out = PROJECT_ROOT / "datasets" / "benchmark" / "dataset_registry.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(inspect_all(), indent=2))
