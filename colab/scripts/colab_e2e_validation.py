"""Run the repository's backend tests and report real-inference evidence separately.

This utility runs agent-level checks against genuine model output when available.
It does not call the authenticated API or prove database and ownership persistence.
"""
from __future__ import annotations

import argparse
import json
import os
import tempfile
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--document", type=Path, help="Same PDF/image sent to OCR and Patram.")
    ap.add_argument("--private-fields", type=Path, help="Runtime-only private Patram response JSON.")
    ap.add_argument("--ocr-report", type=Path, default=Path("colab/reports/ocr_validation.json"))
    ap.add_argument("--patram-report", type=Path, default=Path("colab/reports/patram_inference.json"))
    ap.add_argument("--output", type=Path, default=Path("colab/reports/e2e_validation.json"))
    args = ap.parse_args()
    result = {"created_at_utc": datetime.now(timezone.utc).isoformat(), "classification": "LOCAL_MVP", "real_ocr_validated": False, "real_patram_inference_validated": False, "backend_adapter_integration_validated": False, "application_api_e2e_validated": False, "production_ready": False}
    ocr = json.loads(args.ocr_report.read_text(encoding="utf-8")) if args.ocr_report.exists() else None
    patram = json.loads(args.patram_report.read_text(encoding="utf-8")) if args.patram_report.exists() else None
    result["real_ocr_validated"] = bool(ocr and ocr.get("status") == "COMPLETED" and any(r.get("status") == "OCR_SUCCEEDED" for r in ocr.get("results", [])))
    result["real_patram_inference_validated"] = bool(patram and patram.get("status") == "INFERENCE_SUCCEEDED" and patram.get("real_inference") is True)
    result["blocker"] = "A direct official Transformers run does not prove the PatramGuard adapter or full API/persistence integration; run the repository smoke test on Colab to validate the adapter separately."
    if args.document and args.private_fields and result["real_ocr_validated"] and result["real_patram_inference_validated"]:
        row = next((r for r in ocr.get("results", []) if r.get("file") == args.document.name and r.get("status") == "OCR_SUCCEEDED"), None)
        if row:
            # The detailed values remain on the temporary Colab runtime. Only decision metadata is exported.
            from backend.agents.decision_agent import DecisionAgent
            from backend.agents.risk_agent import RiskAgent
            from backend.agents.verification_agent import VerificationAgent
            from backend.config import Settings
            from backend.model.inference import parse_patram_json_response
            from backend.risk.thresholds import RiskThresholds
            from backend.schemas.models import ExecutionMode
            from backend.processing.pdf_processor import extract_image_page, extract_pdf_pages
            data = json.loads(args.private_fields.read_text(encoding="utf-8"))
            fields = parse_patram_json_response(json.dumps({"fields": [{**f, "evidence_text": f.get("evidence_text", f.get("evidence", ""))} for f in data.get("fields", [])]}))
            with tempfile.TemporaryDirectory(prefix="patramguard-colab-") as temp_dir:
                temp = Path(temp_dir)
                doc = args.document.resolve()
                extracted = extract_pdf_pages(doc, temp / "pages", "colab_e2e") if doc.suffix.lower() == ".pdf" else extract_image_page(doc, temp / "pages", "colab_e2e")
                ocr_texts = row.get("page_texts") or [row.get("text", "")]
                pages = [{"page_number": i + 1, "image_path": str(p.image_path), "text": ocr_texts[i] if i < len(ocr_texts) else "", "lines": []} for i, p in enumerate(extracted.pages)]
                settings = Settings(storage_root=str(temp / "storage"), ocr_engine="tesseract")
                settings.ensure_storage_dirs()
                thresholds = RiskThresholds.from_settings(settings)
                verifications = VerificationAgent(settings).verify_fields("colab_e2e", doc, fields, pages, primary_is_mock=False)
                risks = RiskAgent(thresholds).score_fields(fields, verifications, {p["page_number"]: 0.75 for p in pages})
                decisions = DecisionAgent(thresholds).decide_fields(fields, verifications, risks, "bharatgenai/Patram1.5-7B", False, ExecutionMode.REAL_PATRAM_TRANSFORMERS.value)
                result["verification_decisions"] = [{"field_name": d.field_name, "decision": d.decision.value, "evidence_grounded": d.verification.evidence_grounded, "independent_method": d.verification.independent_method, "risk_score": d.risk.overall_risk} for d in decisions]
                result["evidence_verification_executed"] = True
                result["backend_integration_scope"] = "Existing VerificationAgent, RiskAgent and DecisionAgent were run against genuine model output and OCR text. The PatramGuard adapter is validated separately only if scripts/verify_real_patram.py returns REAL_MODEL_VERIFIED. No API/DB/auth/ownership persistence is claimed."
        else:
            result["evidence_verification_executed"] = False
    if result["real_patram_inference_validated"]:
        os.environ["PATRAM_MODE"] = "transformers"
        if patram.get("resolved_revision"):
            os.environ["PATRAM_MODEL_REVISION"] = patram["resolved_revision"]
        smoke = subprocess.run([sys.executable, "scripts/verify_real_patram.py"], capture_output=True, text=True, cwd=Path(__file__).resolve().parents[2], timeout=1800)
        result["patramguard_adapter_smoke"] = {"exit_code": smoke.returncode, "status": "REAL_MODEL_VERIFIED" if "STATUS: REAL_MODEL_VERIFIED" in smoke.stdout else ("BLOCKED" if "STATUS: BLOCKED" in smoke.stdout else "FAILED")}
        result["backend_adapter_integration_validated"] = result["patramguard_adapter_smoke"]["status"] == "REAL_MODEL_VERIFIED"
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q"], capture_output=True, text=True, cwd=Path(__file__).resolve().parents[2], timeout=900)
    result["backend_tests"] = {"exit_code": proc.returncode, "summary": next((line.strip() for line in reversed(proc.stdout.splitlines()) if " passed" in line or " failed" in line), "No pytest summary"), "mocked_tests_are_real_inference": False}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(args.output), "classification": result["classification"], "backend_test_exit_code": proc.returncode}))
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
