"""Run the labeled synthetic scans through OCR and the application's heuristic policy."""
import json
import tempfile
import time
from pathlib import Path
from statistics import mean

from backend.agents.orchestrator import PatramGuardOrchestrator
from backend.config import Settings
from backend.processing.ingestion import validate_upload
from scripts.benchmark_ocr import _render_case

ROOT = Path(__file__).resolve().parents[1]


def ratio(n, d):
    return round(n / d, 5) if d else None


def summarize(rows):
    n = len(rows)
    present = sum(row["expected"] is not None for row in rows)
    predictions = sum(len(row["values"]) for row in rows)
    correct = sum(row["expected"] is not None and row["expected"] in row["values"] for row in rows)
    accepted = [row for row in rows if "ACCEPT" in row["decisions"]]
    errors = [row for row in rows if not row["exact"]]
    supported = [item for row in rows for item in row["support"]]
    return {
        "n": n, "predictions": predictions, "expected_values": present,
        "exact_match": ratio(n - len(errors), n),
        "precision": ratio(correct, predictions), "recall": ratio(correct, present),
        "f1": ratio(2 * correct, predictions + present),
        "grounding_accuracy": ratio(sum(supported), len(supported)),
        "unsupported_rate": ratio(len(supported) - sum(supported), len(supported)),
        "coverage": ratio(len(accepted), n),
        "accepted_accuracy": ratio(sum(row["exact"] for row in accepted), len(accepted)),
        "false_acceptance": ratio(sum(not row["exact"] for row in accepted), len(errors)),
        "false_rejection": ratio(sum(row["exact"] and row["values"] != [] and
                                     "ABSTAIN" in row["decisions"] for row in rows), correct),
        "review_rate": ratio(sum("SEND_FOR_REVIEW" in row["decisions"] for row in rows), n),
        "abstain_rate": ratio(sum("ABSTAIN" in row["decisions"] for row in rows), n),
    }


def run_case(case, root, pipeline):
    rendered = _render_case(case, root)
    path = root / (case["id"] + ".pdf") if len(rendered) > 1 else rendered[0]
    start = time.perf_counter()
    result = pipeline.run_pipeline(case["id"], path, validate_upload(path.name, path.read_bytes(), pipeline.settings),
                                   requested_fields=list(case["fields"]))
    pages = result["understanding"]["pages"]
    status = [page["preprocessing"]["ocr"]["status"] for page in pages]
    ok = all(s == "EXECUTED" for s in status) and result["status"] == "COMPLETED"
    log = {"id": case["id"], "page_status": status, "completed": ok,
           "latency_ms": round((time.perf_counter() - start) * 1000, 2)}
    truth = case.get("pages", [case["text"]])
    rows = []
    for name, expected in case["fields"].items():
        fields = [f for f in result["fields"] if f.field_name == name]
        values = [f.value for f in fields if f.value is not None]
        decisions = [f.decision.value for f in fields]
        # Ambiguity is correct only when withheld and explicitly flagged.
        exact = values == [expected] if expected is not None else (
            not values or ("ACCEPT" not in decisions and all(f.verification.contradiction_detected for f in fields))
        )
        support = [bool(f.evidence and f.value in truth[f.page_number - 1] and f.verification.evidence_grounded)
                   for f in fields if f.value is not None]
        rows.append({"id": case["id"], "category": case["category"], "field": name, "expected": expected,
                     "values": values, "decisions": decisions, "exact": bool(ok and fields and exact),
                     "support": support, "statuses": [f.verification.verification_status for f in fields]})
    return log, rows


def main():
    cases = json.loads((ROOT / "datasets/ocr_benchmark/manifest.json").read_text(encoding="utf-8"))["cases"]
    logs, rows = [], []
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        settings = Settings(storage_root=directory, patram_mode="heuristic_test_only", ocr_engine="rapidocr_onnxruntime")
        settings.ensure_storage_dirs()
        pipeline = PatramGuardOrchestrator(settings)
        for case in cases:
            start = time.perf_counter()
            try:
                log, records = run_case(case, root, pipeline)
            except Exception as exc:
                log = {"id": case["id"], "completed": False, "error": type(exc).__name__,
                       "latency_ms": round((time.perf_counter() - start) * 1000, 2)}
                records = [{"id": case["id"], "category": case["category"], "field": k, "expected": v,
                            "values": [], "decisions": [], "exact": False, "support": []}
                           for k, v in case["fields"].items()]
            logs.append(log)
            rows.extend(records)
            print(case["id"], log["completed"], flush=True)
    report = {"execution": "CPU RapidOCR + heuristic policy", "real_patram_inference": False,
              "documents": len(logs), "mean_latency_ms": round(mean(log["latency_ms"] for log in logs), 2),
              "failure_rate": ratio(sum(not log["completed"] for log in logs), len(logs)),
              "overall": summarize(rows), "logs": logs, "fields": rows}
    for key in ("category", "field"):
        report["by_" + key] = {k: summarize([r for r in rows if r[key] == k]) for k in sorted({r[key] for r in rows})}
    (ROOT / "results/cpu_policy_validation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(report["overall"])


if __name__ == "__main__":
    main()
