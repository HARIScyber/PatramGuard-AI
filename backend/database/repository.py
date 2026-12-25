"""Database repository helpers for documents, fields, reviews, security, audit, and benchmarks."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import desc
from sqlalchemy.orm import Session

from backend.database.models import (
    AuditLogRecord,
    DocumentRecord,
    EvaluationRunRecord,
    ExtractedFieldRecord,
    PageRecord,
    ReviewItemRecord,
    SecurityEventRecord,
)
from backend.schemas.models import DecisionStatus, SecurityScanResult, VerifiedFieldResult


def _loads(val: Optional[str], default: Any):
    if not val:
        return default
    try:
        return json.loads(val)
    except Exception:
        return default


def create_document(
    db: Session,
    document_id: str,
    owner_id: Optional[str],
    filename: str,
    content_type: str,
    file_path: str,
    sha256: str,
    size_bytes: int,
    metadata: Optional[Dict[str, Any]] = None,
) -> DocumentRecord:
    rec = DocumentRecord(
        document_id=document_id,
        owner_id=owner_id,
        filename=filename,
        content_type=content_type,
        file_path=file_path,
        sha256=sha256,
        size_bytes=size_bytes,
        status="UPLOADED",
        metadata_json=json.dumps(metadata or {}),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def save_pipeline_result(
    db: Session,
    doc: DocumentRecord,
    pipeline_out: Dict[str, Any],
    task: str,
) -> None:
    security: SecurityScanResult = pipeline_out["security"]
    understanding = pipeline_out.get("understanding")
    fields: List[VerifiedFieldResult] = pipeline_out.get("fields", [])

    # Clear prior results on re-run
    db.query(PageRecord).filter(PageRecord.document_id == doc.document_id).delete()
    db.query(ReviewItemRecord).filter(ReviewItemRecord.document_id == doc.document_id).delete()
    db.query(ExtractedFieldRecord).filter(ExtractedFieldRecord.document_id == doc.document_id).delete()

    doc.status = pipeline_out["status"]
    doc.security_status = security.status.value
    doc.quarantined = bool(security.quarantined)
    doc.quarantine_path = pipeline_out.get("quarantine_path")
    doc.model_used = pipeline_out.get("model_name")
    doc.execution_mode = pipeline_out.get("execution_mode", "heuristic_test_only")
    doc.is_mock_model = bool(pipeline_out.get("is_mock_model", True))
    doc.task = task
    doc.raw_model_response = str(pipeline_out.get("raw_model_response", ""))
    doc.processing_time_ms = float(pipeline_out.get("total_latency_ms", 0.0))
    doc.security_json = json.dumps(security.model_dump())

    if understanding:
        doc.page_count = int(understanding.get("page_count", 0))
        doc.metadata_json = json.dumps(understanding.get("metadata", {}))
        for p in understanding.get("pages", []):
            q = p.get("quality", {})
            db.add(
                PageRecord(
                    document_id=doc.document_id,
                    page_number=int(p["page_number"]),
                    image_path=str(p["image_path"]),
                    preprocessed_path=str(p.get("preprocessed_path", "")),
                    width=int(p.get("width", 0)),
                    height=int(p.get("height", 0)),
                    quality_score=float(q.get("quality_score", 0.0)),
                    quality_grade=str(q.get("quality_grade", "unknown")),
                    quality_json=json.dumps(q),
                    preprocessing_json=json.dumps(p.get("preprocessing", {})),
                )
            )

    for alert in security.alerts:
        sev = "critical" if security.quarantined else ("warning" if security.status.value == "WARNING" else "info")
        db.add(
            SecurityEventRecord(
                document_id=doc.document_id,
                event_type="security_scan_alert",
                severity=sev,
                message=alert,
                details_json=json.dumps({"status": security.status.value}),
            )
        )

    for step in pipeline_out.get("audit_steps", []):
        db.add(
            AuditLogRecord(
                document_id=doc.document_id,
                agent=str(step.get("agent", "")),
                stage=str(step.get("stage", "")),
                status=str(step.get("status", "")),
                duration_ms=float(step.get("duration_ms", 0.0)),
                details=str(step.get("details", "")),
            )
        )

    for fld in fields:
        db.add(
            ExtractedFieldRecord(
                field_id=fld.field_id,
                document_id=doc.document_id,
                field_name=fld.field_name,
                field_type=fld.field_type,
                value=fld.value,
                masked_value=fld.masked_value,
                page_number=fld.page_number,
                criticality=fld.criticality.value,
                decision=fld.decision.value,
                decision_codes_json=json.dumps(fld.decision_codes),
                decision_reasons_json=json.dumps(fld.decision_reasons),
                overall_risk=fld.risk.overall_risk,
                risk_json=json.dumps(fld.risk.model_dump()),
                verification_json=json.dumps(fld.verification.model_dump()),
                evidence_json=json.dumps([e.model_dump() for e in fld.evidence]),
                pii_detected=fld.pii_detected,
                pii_types_json=json.dumps(fld.pii_types),
                model_name=fld.model_name,
                execution_mode=fld.execution_mode.value,
                is_mock_model=fld.is_mock_model,
            )
        )
        if fld.decision in (DecisionStatus.SEND_FOR_REVIEW, DecisionStatus.ABSTAIN):
            db.add(
                ReviewItemRecord(
                    review_id=f"rev_{uuid.uuid4().hex[:12]}",
                    document_id=doc.document_id,
                    field_id=fld.field_id,
                    field_name=fld.field_name,
                    model_value=fld.value,
                    model_decision=fld.decision.value,
                    independent_value=fld.verification.independent_value,
                    crop_value=fld.verification.crop_value,
                    overall_risk=fld.risk.overall_risk,
                    status="PENDING",
                )
            )

    doc.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(doc)


def serialize_document(doc: DocumentRecord) -> Dict[str, Any]:
    return {
        "document_id": doc.document_id,
        "owner_id": doc.owner_id,
        "filename": doc.filename,
        "content_type": doc.content_type,
        "sha256": doc.sha256,
        "size_bytes": doc.size_bytes,
        "page_count": doc.page_count,
        "status": doc.status,
        "security_status": doc.security_status,
        "quarantined": bool(doc.quarantined),
        "model_used": doc.model_used,
        "execution_mode": getattr(doc, "execution_mode", None) or "heuristic_test_only",
        "is_mock_model": bool(doc.is_mock_model),
        "task": doc.task,
        "metadata": _loads(doc.metadata_json, {}),
        "security": _loads(doc.security_json, {}),
        "processing_time_ms": doc.processing_time_ms,
        "created_at": doc.created_at.isoformat() + "Z" if doc.created_at else None,
        "updated_at": doc.updated_at.isoformat() + "Z" if doc.updated_at else None,
    }


def serialize_field(rec: ExtractedFieldRecord) -> Dict[str, Any]:
    return {
        "review_status": rec.review_item.status if rec.review_item else "NOT_REQUIRED",
        "field_id": rec.field_id,
        "document_id": rec.document_id,
        "field_name": rec.field_name,
        "field_type": rec.field_type,
        "value": rec.value,
        "masked_value": rec.masked_value,
        "page_number": rec.page_number,
        "criticality": rec.criticality,
        "decision": rec.decision,
        "decision_codes": _loads(rec.decision_codes_json, []),
        "decision_reasons": _loads(rec.decision_reasons_json, []),
        "overall_risk": rec.overall_risk,
        "risk": _loads(rec.risk_json, {}),
        "verification": _loads(rec.verification_json, {}),
        "evidence": _loads(rec.evidence_json, []),
        "pii_detected": bool(rec.pii_detected),
        "pii_types": _loads(rec.pii_types_json, []),
        "model_name": rec.model_name,
        "execution_mode": getattr(rec, "execution_mode", None) or "heuristic_test_only",
        "is_mock_model": bool(rec.is_mock_model),
        "created_at": rec.created_at.isoformat() + "Z" if rec.created_at else None,
    }


def serialize_review(rec: ReviewItemRecord) -> Dict[str, Any]:
    fld = rec.field
    return {
        "review_id": rec.review_id,
        "document_id": rec.document_id,
        "field_id": rec.field_id,
        "field_name": rec.field_name,
        "model_value": rec.model_value,
        "model_decision": rec.model_decision,
        "independent_value": rec.independent_value,
        "crop_value": rec.crop_value,
        "overall_risk": rec.overall_risk,
        "status": rec.status,
        "reviewer_action": rec.reviewer_action,
        "reviewer_value": rec.reviewer_value,
        "reviewer_name": rec.reviewer_name,
        "reviewer_notes": rec.reviewer_notes,
        "evidence": _loads(fld.evidence_json, []) if fld else [],
        "decision_reasons": _loads(fld.decision_reasons_json, []) if fld else [],
        "verification": _loads(fld.verification_json, {}) if fld else {},
        "risk": _loads(fld.risk_json, {}) if fld else {},
        "page_number": fld.page_number if fld else 1,
        "created_at": rec.created_at.isoformat() + "Z" if rec.created_at else None,
        "reviewed_at": rec.reviewed_at.isoformat() + "Z" if rec.reviewed_at else None,
    }


def save_evaluation_run(db: Session, report: Dict[str, Any]) -> EvaluationRunRecord:
    rec = EvaluationRunRecord(
        run_id=report["run_id"],
        dataset=report["dataset"],
        split=report.get("split", "test"),
        model_name=report.get("model_name", "unknown"),
        is_mock_model=bool(report.get("is_mock_model", True)),
        total_samples=int(report.get("total_samples", 0)),
        summary_json=json.dumps(report.get("summary", {})),
        experiments_json=json.dumps(report.get("experiments", [])),
        risk_coverage_json=json.dumps(report.get("risk_coverage_curve", [])),
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def list_evaluation_runs(db: Session, limit: int = 10) -> List[Dict[str, Any]]:
    rows = db.query(EvaluationRunRecord).order_by(desc(EvaluationRunRecord.created_at)).limit(limit).all()
    return [
        {
            "run_id": r.run_id,
            "dataset": r.dataset,
            "split": r.split,
            "model_name": r.model_name,
            "is_mock_model": bool(r.is_mock_model),
            "total_samples": r.total_samples,
            "summary": _loads(r.summary_json, {}),
            "experiments": _loads(r.experiments_json, []),
            "risk_coverage_curve": _loads(r.risk_coverage_json, []),
            "created_at": r.created_at.isoformat() + "Z" if r.created_at else None,
        }
        for r in rows
    ]
