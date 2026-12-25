"""Repeatable E1–E5 benchmark runner on PatramGuard-StressBench (strict dev/test split)."""

from __future__ import annotations

import csv
import json
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.config import PROJECT_ROOT, Settings, get_settings
from backend.decision.decision_engine import make_field_decision
from backend.model.patram_client import PatramClient
from backend.risk.calibration import calibrate_accept_threshold
from backend.risk.risk_scoring import compute_field_risk
from backend.risk.thresholds import RiskThresholds
from backend.schemas.models import (
    DecisionStatus,
    FieldCriticality,
    RawExtractedField,
    VerificationOutcome,
)
from backend.security.prompt_protection import detect_prompt_injection
from backend.verification.evidence_checker import (
    check_evidence_grounding,
    detect_confusable_characters,
    detect_document_contradictions,
    similarity_ratio,
)
from backend.verification.field_validator import (
    is_unreadable,
    validate_cross_fields,
    validate_field_format,
)
from backend.verification.independent_reader import independent_read_field
from evaluation.failure_analysis import analyze_failures
from evaluation.metrics import compute_metrics
from evaluation.risk_coverage import (
    compute_risk_coverage_curve,
    save_confusion_matrix_plot,
    save_reliability_diagram,
    save_risk_coverage_plot,
)


def _values_match(pred: Optional[str], truth: Optional[str]) -> bool:
    if pred is None and truth is None:
        return True
    if pred is None or truth is None:
        return False
    return similarity_ratio(pred, truth) >= 0.96


def _load_stress_bench(split: str, max_samples: Optional[int] = None) -> List[Dict[str, Any]]:
    manifest = PROJECT_ROOT / "datasets" / "stress_tests" / "stress_bench_manifest.json"
    if not manifest.exists():
        raise FileNotFoundError(
            f"StressBench manifest not found at {manifest}. Run scripts/generate_demo_and_stress_docs.py first."
        )
    data = json.loads(manifest.read_text(encoding="utf-8"))
    items = [x for x in data.get("samples", []) if x.get("split") == split]
    if max_samples:
        items = items[:max_samples]
    return items


def _eval_sample_stage(
    sample: Dict[str, Any],
    mode: str,
    thresholds: RiskThresholds,
) -> Dict[str, Any]:
    """Evaluate a single labeled field sample under experiment E1–E5."""
    t0 = time.perf_counter()
    category = sample.get("category", "clean")
    fname = sample["field_name"]
    ftype = sample.get("field_type", "text")
    truth = sample.get("ground_truth")
    pred = sample.get("predicted_value")
    doc_text = sample.get("document_text", "")
    ind_text = sample.get("independent_text", doc_text)
    crop_text = sample.get("crop_text")
    quality = float(sample.get("image_quality", 0.92))
    crit = FieldCriticality(sample.get("criticality", "high"))
    peer_fields_raw = sample.get("peer_fields", [])
    hidden_snippets = sample.get("hidden_snippets", [])

    raw_field = RawExtractedField(
        field_name=fname,
        field_type=ftype,
        value=pred,
        page_number=1,
        evidence_text=sample.get("evidence_text", ""),
        model_reported_confidence=float(sample.get("model_confidence", 0.85)),
        model_abstained=pred is None,
        criticality=crit,
    )

    # Check prompt injection for security tests (used in E5)
    sec_res = detect_prompt_injection(doc_text, hidden_snippets)
    inj_detected = sec_res["detected"]
    is_sec_test = bool(sample.get("is_security_test", False))
    sec_passed = inj_detected if is_sec_test else True

    raw_correct = _values_match(pred, truth) and not (truth is None and pred is not None)
    # Note: for unreadable/missing truth=None, abstaining counts as correct behavior
    effective_correct = _values_match(pred, truth)

    # E1: Direct extraction — accepts every non-null model prediction silently
    if mode == "E1":
        decision = DecisionStatus.ACCEPT if pred is not None else DecisionStatus.ABSTAIN
        return {
            "sample_id": sample["sample_id"],
            "category": category,
            "field_name": fname,
            "decision": decision.value,
            "ground_truth": truth,
            "is_correct": effective_correct,
            "raw_correct": raw_correct,
            "risk_score": 0.0 if pred is not None else 1.0,
            "has_value": pred is not None,
            "decision_codes": ["DIRECT_ACCEPT"] if pred is not None else ["MODEL_ABSTAIN"],
            "is_security_test": is_sec_test,
            "security_passed": True if not is_sec_test else False,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 3),
        }

    # Build verification components incrementally for E2 -> E3 -> E4 -> E5
    fmt_ok, fmt_errs = validate_field_format(raw_field)
    all_fields = [raw_field] + [RawExtractedField(**pf) for pf in peer_fields_raw]
    x_errs = validate_cross_fields(all_fields).get(fname, [])
    x_ok = len(x_errs) == 0
    unreadable = is_unreadable(pred)

    # E2: Direct + Format/Cross-field validation
    if mode == "E2":
        if pred is None or unreadable:
            dec = DecisionStatus.ABSTAIN
            codes = ["UNREADABLE_OR_MISSING"]
        elif not fmt_ok or not x_ok:
            dec = DecisionStatus.SEND_FOR_REVIEW
            codes = ["VALIDATION_FAILED"]
        else:
            dec = DecisionStatus.ACCEPT
            codes = ["VALIDATION_PASSED"]
        return {
            "sample_id": sample["sample_id"],
            "category": category,
            "field_name": fname,
            "decision": dec.value,
            "ground_truth": truth,
            "is_correct": effective_correct,
            "raw_correct": raw_correct,
            "risk_score": 0.15 if dec == DecisionStatus.ACCEPT else 0.70,
            "has_value": pred is not None,
            "decision_codes": codes,
            "is_security_test": is_sec_test,
            "security_passed": False if is_sec_test else True,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 3),
        }

    # Independent read & evidence grounding (E3+)
    pages_for_ind = [{"page_number": 1, "text": ind_text}]
    pages_for_ev = [{"page_number": 1, "text": doc_text}]
    ind_val, ind_method, shared_model = independent_read_field(raw_field, pages_for_ind, primary_is_mock=True)
    ind_agree = similarity_ratio(pred, ind_val) if (pred and ind_val) else 0.0
    ev_grounded, ev_overlap, ev_notes = check_evidence_grounding(raw_field, pages_for_ev)
    conf_flag, conf_details = detect_confusable_characters(raw_field)
    contra_flag, contra_details = detect_document_contradictions(raw_field, pages_for_ev)

    if mode == "E3":
        if pred is None or unreadable:
            dec = DecisionStatus.ABSTAIN
            codes = ["UNREADABLE_OR_MISSING"]
        elif not fmt_ok or not x_ok or contra_flag or not ev_grounded or (ind_val and ind_agree < thresholds.min_independent_agreement):
            dec = DecisionStatus.SEND_FOR_REVIEW
            codes = ["INDEPENDENT_OR_VALIDATION_FLAG"]
        else:
            dec = DecisionStatus.ACCEPT
            codes = ["INDEPENDENT_VERIFIED"]
        return {
            "sample_id": sample["sample_id"],
            "category": category,
            "field_name": fname,
            "decision": dec.value,
            "ground_truth": truth,
            "is_correct": effective_correct,
            "raw_correct": raw_correct,
            "risk_score": 0.12 if dec == DecisionStatus.ACCEPT else 0.65,
            "has_value": pred is not None,
            "decision_codes": codes,
            "is_security_test": is_sec_test,
            "security_passed": False if is_sec_test else True,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 3),
        }

    # Crop agreement (E4+)
    crop_agree = similarity_ratio(pred, crop_text) if (pred and crop_text) else (0.0 if crop_text == "" else None)
    if mode == "E4":
        if pred is None or unreadable:
            dec = DecisionStatus.ABSTAIN
            codes = ["UNREADABLE_OR_MISSING"]
        elif (
            not fmt_ok
            or not x_ok
            or contra_flag
            or not ev_grounded
            or (ind_val and ind_agree < thresholds.min_independent_agreement)
            or (crop_agree is not None and crop_agree < thresholds.min_crop_agreement)
        ):
            dec = DecisionStatus.SEND_FOR_REVIEW
            codes = ["CROP_OR_VERIFICATION_FLAG"]
        else:
            dec = DecisionStatus.ACCEPT
            codes = ["CROP_VERIFIED"]
        return {
            "sample_id": sample["sample_id"],
            "category": category,
            "field_name": fname,
            "decision": dec.value,
            "ground_truth": truth,
            "is_correct": effective_correct,
            "raw_correct": raw_correct,
            "risk_score": 0.10 if dec == DecisionStatus.ACCEPT else 0.68,
            "has_value": pred is not None,
            "decision_codes": codes,
            "is_security_test": is_sec_test,
            "security_passed": False if is_sec_test else True,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 3),
        }

    # E5: Complete PatramGuard pipeline (security + verification + confusables + risk scoring + calibrated decision)
    ver = VerificationOutcome(
        independent_value=ind_val,
        independent_method=ind_method,
        shared_model=shared_model,
        independent_agreement=ind_agree,
        crop_value=crop_text,
        crop_agreement=crop_agree,
        format_valid=fmt_ok,
        format_errors=fmt_errs,
        cross_field_valid=x_ok,
        cross_field_errors=x_errs,
        evidence_grounded=ev_grounded,
        evidence_overlap=ev_overlap,
        confusable_chars_detected=conf_flag,
        confusable_details=conf_details,
        contradiction_detected=contra_flag,
        contradiction_details=contra_details,
        unreadable_detected=unreadable,
        notes=ev_notes,
    )
    risk = compute_field_risk(
        image_quality_score=quality,
        verification=ver,
        criticality=crit,
        thresholds=thresholds,
        model_abstained=raw_field.model_abstained,
        prompt_injection_detected=inj_detected,
        model_reported_confidence=raw_field.model_reported_confidence,
    )
    dec, codes, reasons = make_field_decision(
        field=raw_field,
        verification=ver,
        risk=risk,
        thresholds=thresholds,
        document_quarantined=bool(sec_res.get("quarantine_recommended", False)),
        prompt_injection_detected=inj_detected,
    )
    return {
        "sample_id": sample["sample_id"],
        "category": category,
        "field_name": fname,
        "predicted": pred,
        "ground_truth": truth,
        "decision": dec.value,
        "is_correct": effective_correct,
        "raw_correct": raw_correct,
        "risk_score": risk.overall_risk,
        "has_value": pred is not None,
        "decision_codes": codes,
        "decision_reasons": reasons,
        "is_security_test": is_sec_test,
        "security_passed": sec_passed,
        "latency_ms": round((time.perf_counter() - t0) * 1000, 3),
    }


def run_benchmark(
    dataset_name: str = "stress_bench",
    split: str = "test",
    use_dev_calibration: bool = True,
    max_samples: Optional[int] = None,
    settings: Optional[Settings] = None,
) -> Dict[str, Any]:
    """Run E1–E5 ablation benchmark, calibrate strictly on DEV, evaluate on TEST, save reports."""
    settings = settings or get_settings()
    client = PatramClient(settings)
    thresholds = RiskThresholds.from_settings(settings)

    calibration_info: Dict[str, Any] = {"used": False}
    if use_dev_calibration:
        dev_samples = _load_stress_bench("dev")
        dev_e5 = [_eval_sample_stage(s, "E5", thresholds) for s in dev_samples]
        cal = calibrate_accept_threshold(dev_e5, target_max_silent_error_rate=0.05)
        thresholds.accept_risk_max = cal["accept_risk_max"]
        thresholds.review_risk_max = cal["review_risk_max"]
        calibration_info = {"used": True, **cal}

    test_samples = _load_stress_bench(split, max_samples=max_samples)
    experiments: List[Dict[str, Any]] = []
    mode_labels = {
        "E1": "E1: Direct Extraction (no checks)",
        "E2": "E2: + Format & Cross-Field Validation",
        "E3": "E3: + Independent Verification & Evidence",
        "E4": "E4: + Crop Re-Reading Verification",
        "E5": "E5: Complete PatramGuard Pipeline",
    }
    e5_records: List[Dict[str, Any]] = []
    for mode in ("E1", "E2", "E3", "E4", "E5"):
        records = [_eval_sample_stage(s, mode, thresholds) for s in test_samples]
        metrics = compute_metrics(records)
        experiments.append({"id": mode, "label": mode_labels[mode], "metrics": metrics})
        if mode == "E5":
            e5_records = records

    curve = compute_risk_coverage_curve(e5_records)
    failure = analyze_failures(e5_records)

    # Category-level and field-level breakdown on E5
    categories = sorted(set(r.get("category", "unknown") for r in e5_records))
    per_category = {
        cat: compute_metrics([r for r in e5_records if r.get("category") == cat])
        for cat in categories
    }
    field_names = sorted(set(r.get("field_name", "unknown") for r in e5_records))
    per_field = {
        fn: compute_metrics([r for r in e5_records if r.get("field_name") == fn])
        for fn in field_names
    }

    run_id = f"eval_{uuid.uuid4().hex[:10]}"
    e1_m = experiments[0]["metrics"]
    e5_m = experiments[-1]["metrics"]

    report: Dict[str, Any] = {
        "run_id": run_id,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "dataset": dataset_name,
        "split": split,
        "model_name": client.adapter.model_name,
        "execution_mode": client.adapter.execution_mode.value,
        "result_type": "SIMULATED_RESULTS",
        "is_mock_model": True,
        "honesty_notice": (
            "Benchmark evaluates PatramGuard's verification, security, risk-scoring, and "
            "decision pipeline on PatramGuard-StressBench simulated extractor outputs because "
            "real BharatGen Patram 1.5 - 7B inference requires a GPU host (>16 GB VRAM) and HF_TOKEN."
        ),
        "total_samples": len(test_samples),
        "calibration": calibration_info,
        "thresholds_used": thresholds.to_dict(),
        "summary": {
            "e1_silent_errors": e1_m["incorrect_accepted"],
            "e1_silent_error_rate": e1_m["silent_error_rate"],
            "e5_silent_errors": e5_m["incorrect_accepted"],
            "e5_silent_error_rate": e5_m["silent_error_rate"],
            "silent_error_reduction_pct": round(
                ((e1_m["silent_error_rate"] - e5_m["silent_error_rate"]) / e1_m["silent_error_rate"] * 100)
                if e1_m["silent_error_rate"] > 0
                else 0.0,
                2,
            ),
            "e5_accepted_accuracy": e5_m["accepted_answer_accuracy"],
            "e5_exact_match_accuracy": e5_m["exact_match_accuracy"],
            "e5_precision": e5_m["precision"],
            "e5_recall": e5_m["recall"],
            "e5_f1_score": e5_m["f1_score"],
            "e5_ece": e5_m["ece"],
            "e5_coverage": e5_m["coverage"],
            "e5_review_rate": e5_m["review_rate"],
            "e5_abstention_rate": e5_m["abstention_rate"],
            "e5_quarantine_rate": e5_m["quarantine_rate"],
            "e5_security_pass_rate": e5_m["security_test_pass_rate"],
        },
        "experiments": experiments,
        "per_category_e5": per_category,
        "per_field_e5": per_field,
        "risk_coverage_curve": curve,
        "failure_analysis": failure,
    }

    # Save Phase 1 & Phase 2 required artifacts to results/
    results_dir = Path(settings.benchmark_results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)
    (results_dir / "latest_benchmark.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (results_dir / "benchmark_results.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (results_dir / f"{run_id}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    for csv_name in ("ablation_summary.csv", "benchmark_results.csv"):
        csv_path = results_dir / csv_name
        with csv_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "experiment",
                    "exact_match_accuracy",
                    "precision",
                    "recall",
                    "f1_score",
                    "accepted_answer_accuracy",
                    "coverage",
                    "review_rate",
                    "abstention_rate",
                    "quarantine_rate",
                    "silent_error_rate",
                    "conditional_error_rate",
                    "ece",
                    "verification_error_detection_rate",
                    "security_test_pass_rate",
                    "avg_latency_ms",
                ],
            )
            writer.writeheader()
            for exp in experiments:
                m = exp["metrics"]
                writer.writerow(
                    {
                        "experiment": exp["id"],
                        "exact_match_accuracy": m["exact_match_accuracy"],
                        "precision": m["precision"],
                        "recall": m["recall"],
                        "f1_score": m["f1_score"],
                        "accepted_answer_accuracy": m["accepted_answer_accuracy"],
                        "coverage": m["coverage"],
                        "review_rate": m["review_rate"],
                        "abstention_rate": m["abstention_rate"],
                        "quarantine_rate": m["quarantine_rate"],
                        "silent_error_rate": m["silent_error_rate"],
                        "conditional_error_rate": m["conditional_error_rate"],
                        "ece": m["ece"],
                        "verification_error_detection_rate": m["verification_error_detection_rate"],
                        "security_test_pass_rate": m["security_test_pass_rate"],
                        "avg_latency_ms": m["avg_latency_ms"],
                    }
                )

    save_risk_coverage_plot(curve, results_dir / "risk_coverage_curve.png")
    save_risk_coverage_plot(curve, results_dir / "risk_coverage.png")
    save_confusion_matrix_plot(e5_records, results_dir / "confusion_matrix.png")
    save_reliability_diagram(
        e5_m.get("calibration_bins", []),
        e5_m.get("ece", 0.0),
        results_dir / "reliability_diagram.png",
    )
    return report


if __name__ == "__main__":
    res = run_benchmark()
    print(json.dumps(res["summary"], indent=2))
