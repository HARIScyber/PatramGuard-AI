"""Hard-timeout local Patram worker; the parent process owns termination."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from backend.config import Settings
from backend.model.patram_client import ModelAdapterError, TransformersPatramAdapter
from backend.schemas.models import ExtractionTask


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", required=True)
    args = parser.parse_args()
    try:
        request = json.loads(Path(args.request).read_text(encoding="utf-8"))
        settings = Settings(
            patram_mode="transformers",
            patram_model_id=request["model_id"],
            patram_model_revision=request["model_revision"],
            patram_trust_remote_code=bool(request["trust_remote_code"]),
            patram_max_new_tokens=int(request["max_new_tokens"]),
        )
        adapter = TransformersPatramAdapter(settings)
        result = adapter._extract_in_process(
            [Path(path) for path in request["image_paths"]],
            request["page_texts"],
            ExtractionTask(request["task"]),
            request.get("question"),
            request.get("requested_fields"),
        )
        result["fields"] = [field.model_dump(mode="json") for field in result["fields"]]
        print(json.dumps(result, separators=(",", ":")))
        return 0
    except ModelAdapterError as exc:
        print(json.dumps({"error_code": exc.error_code, "details": exc.details, "model_state": exc.model_state}, separators=(",", ":")))
        return 2
    except Exception as exc:
        print(json.dumps({"error_code": "MODEL_WORKER_CRASH", "details": {"exception": type(exc).__name__}, "model_state": "MODEL_FAILED"}, separators=(",", ":")))
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
