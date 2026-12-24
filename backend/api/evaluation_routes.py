"""Evaluation benchmark trigger, results retrieval, and dashboard summary routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc
from sqlalchemy.orm import Session

from backend.config import Settings, get_settings
from backend.database.models import DocumentRecord, ExtractedFieldRecord, ReviewItemRecord, SecurityEventRecord, get_db
from backend.database.repository import list_evaluation_runs, save_evaluation_run, serialize_document
from backend.security.access_control import get_admin_principal
from backend.schemas.models import EvaluationRunRequest

router = APIRouter(prefix="/api/v1", tags=["evaluation"])


@router.post("/evaluation/run", dependencies=[Depends(get_admin_principal)])
def run_evaluation(
    payload: EvaluationRunRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    from evaluation.benchmark_runner import run_benchmark

    try:
        report = run_benchmark(
            dataset_name=payload.dataset,
            split=payload.split,
            use_dev_calibration=payload.use_dev_calibration,
            max_samples=payload.max_samples,
            settings=settings,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Benchmark failed: {exc}") from exc

    save_evaluation_run(db, report)
    return report


@router.get("/evaluation/results", dependencies=[Depends(get_admin_principal)])
def get_evaluation_results(db: Session = Depends(get_db)):
    runs = list_evaluation_runs(db, limit=10)
    return {
        "latest": runs[0] if runs else None,
        "runs": runs,
    }


@router.get("/dashboard/summary", dependencies=[Depends(get_admin_principal)])
def get_dashboard_summary(db: Session = Depends(get_db)):
    docs = db.query(DocumentRecord).order_by(desc(DocumentRecord.created_at)).all()
    fields = db.query(ExtractedFieldRecord).all()
    pending_reviews = db.query(ReviewItemRecord).filter(ReviewItemRecord.status == "PENDING").count()
    sec_alerts = db.query(SecurityEventRecord).count()
    eval_runs = list_evaluation_runs(db, limit=1)
    latest_eval = eval_runs[0] if eval_runs else None

    accepted = sum(1 for f in fields if f.decision == "ACCEPT")
    review = sum(1 for f in fields if f.decision == "SEND_FOR_REVIEW")
    abstained = sum(1 for f in fields if f.decision == "ABSTAIN")

    silent_errors = None
    silent_error_rate = None
    if latest_eval and latest_eval.get("summary"):
        silent_errors = latest_eval["summary"].get("e5_silent_errors")
        silent_error_rate = latest_eval["summary"].get("e5_silent_error_rate")

    return {
        "total_documents": len(docs),
        "quarantined_documents": sum(1 for d in docs if d.quarantined),
        "total_fields": len(fields),
        "accepted_fields": accepted,
        "review_fields": review,
        "abstained_fields": abstained,
        "pending_reviews": pending_reviews,
        "security_alerts": sec_alerts,
        "benchmark_silent_errors": silent_errors,
        "benchmark_silent_error_rate": silent_error_rate,
        "benchmark_is_mock": latest_eval.get("is_mock_model") if latest_eval else None,
        "recent_documents": [serialize_document(d) for d in docs[:6]],
    }
