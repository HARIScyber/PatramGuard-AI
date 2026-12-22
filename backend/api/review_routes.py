"""Human review queue and reviewer decision endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session

from backend.database.models import AuditLogRecord, ReviewItemRecord, get_db
from backend.database.repository import serialize_review
from backend.schemas.models import ReviewDecisionRequest
from backend.security.access_control import verify_reviewer_key

router = APIRouter(prefix="/api/v1", tags=["reviews"])


@router.get("/reviews")
def list_reviews(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
):
    q = db.query(ReviewItemRecord)
    if status_filter:
        q = q.filter(ReviewItemRecord.status == status_filter.upper())
    rows = q.order_by(desc(ReviewItemRecord.created_at)).all()
    return {
        "reviews": [serialize_review(r) for r in rows],
        "pending_count": sum(1 for r in rows if r.status == "PENDING"),
    }


@router.post("/reviews/{review_id}/decision", dependencies=[Depends(verify_reviewer_key)])
def submit_review_decision(
    review_id: str,
    payload: ReviewDecisionRequest,
    db: Session = Depends(get_db),
):
    item = db.query(ReviewItemRecord).filter(ReviewItemRecord.review_id == review_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Review item not found.")

    if payload.action == "correct" and not (payload.corrected_value or "").strip():
        raise HTTPException(status_code=400, detail="corrected_value is required when action is 'correct'.")

    # Record reviewer decision SEPARATELY from model decision
    item.status = "RESOLVED"
    item.reviewer_action = payload.action
    item.reviewer_value = (
        payload.corrected_value.strip()
        if payload.action == "correct"
        else (item.model_value if payload.action == "accept" else None)
    )
    item.reviewer_name = payload.reviewer_name
    item.reviewer_notes = payload.notes
    item.reviewed_at = datetime.utcnow()

    db.add(
        AuditLogRecord(
            document_id=item.document_id,
            agent="HumanReviewer",
            stage="review_decision",
            status=payload.action.upper(),
            duration_ms=0.0,
            details=(
                f"reviewer={payload.reviewer_name}, field={item.field_name}, "
                f"model_decision={item.model_decision}, action={payload.action}"
            ),
        )
    )
    db.commit()
    db.refresh(item)
    return serialize_review(item)
