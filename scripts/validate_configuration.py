"""Check repository configuration and application imports without a live server."""
import json
from pathlib import Path

import yaml

from backend.main import app


def main():
    root = Path(__file__).resolve().parents[1]
    workflow = yaml.load((root / ".github/workflows/ci.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    for job in ("frontend", "backend"):
        assert workflow["jobs"][job]["steps"]
    assert "pull_request" in workflow["on"]
    assert "phase5/**" in workflow["on"]["push"]["branches"]
    for name in ("frontend/package.json", "frontend/package-lock.json", "datasets/ocr_benchmark/manifest.json",
                 "colab/patramguard_colab_gpu.ipynb"):
        json.loads((root / name).read_text(encoding="utf-8"))
    assert "/api/v1/documents/upload" in app.openapi()["paths"]
    print("Workflow structure, JSON files and API schema passed.")


if __name__ == "__main__":
    main()
