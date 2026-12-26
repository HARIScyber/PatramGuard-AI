"""Check repository configuration and application imports without a live server."""
import json
from pathlib import Path

import yaml

from backend.main import app


def main():
    root = Path(__file__).resolve().parents[1]
    workflow = yaml.safe_load((root / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
    for job in ("frontend", "backend", "hosted-workspace"):
        assert workflow["jobs"][job]["steps"]
    assert "pull_request" in workflow["on"]
    assert "phase5/**" in workflow["on"]["push"]["branches"]
    service = yaml.safe_load((root / "render.yaml").read_text(encoding="utf-8"))["services"][0]
    assert service["branch"] == "main" and service["branch"] in workflow["on"]["push"]["branches"]
    assert service["autoDeployTrigger"] == "checksPass"
    assert (root / service["dockerfilePath"]).is_file()
    variables = {entry["key"]: entry for entry in service["envVars"]}
    for key in ("ADMIN_API_KEY", "WORKSPACE_PASSWORD"):
        assert variables[key] == {"key": key, "generateValue": True}
    for key, entry in variables.items():
        if key.endswith(("_PASSWORD", "_KEY", "_TOKEN", "_SECRET", "_URL")):
            assert "value" not in entry, f"Use a secret variable for {key}"
    for name in ("frontend/package.json", "frontend/package-lock.json", "datasets/ocr_benchmark/manifest.json",
                 "colab/patramguard_colab_gpu.ipynb"):
        json.loads((root / name).read_text(encoding="utf-8"))
    assert "/api/v1/documents/upload" in app.openapi()["paths"]
    print("Workflow structure, JSON files and API schema passed.")


if __name__ == "__main__":
    main()
