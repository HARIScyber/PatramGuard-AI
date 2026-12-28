"""Verification, results, and evidence retrieval routes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.agents.orchestrator import PatramGuardOrchestrator
from backend.config import Settings, get_settings
from backend.model.runtime import get_patram_client
from backend.database.models import DocumentRecord, ExtractedFieldRecord, PageRecord, get_db
from backend.database.repository import save_pipeline_result, serialize_document, serialize_field
from backend.processing.ingestion import validate_upload
from backend.schemas.models import ExtractionTask
from backend.security.access_control import Principal, authorize_document_access, get_current_principal
from backend.security.resource_controls import document_job, enforce_processing_rate

router = APIRouter(prefix="/api/v1", tags=["verification"])


@router.post("/documents/{document_id}/verify", dependencies=[Depends(get_current_principal)])
def verify_document(
    document_id: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    patram_client=Depends(get_patram_client),
    principal: Principal = Depends(get_current_principal),
):
    doc = db.query(DocumentRecord).filter(DocumentRecord.document_id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    authorize_document_access(doc, principal)
    file_path = Path(doc.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Stored document file is missing.")

    try:
        task_enum = ExtractionTask(doc.task)
    except ValueError:
        task_enum = ExtractionTask.GENERAL

    validation = validate_upload(doc.filename, file_path.read_bytes(), settings)
    enforce_processing_rate(principal.credential_id or principal.subject, settings)
    with document_job(settings, principal.subject):
        orchestrator = PatramGuardOrchestrator(settings=settings, patram_client=patram_client)
        out = orchestrator.run_pipeline(
            document_id=doc.document_id,
            file_path=file_path,
            validation=validation,
            task=task_enum,
        )
    save_pipeline_result(db, doc, out, task=task_enum.value)

    rows = db.query(ExtractedFieldRecord).filter(ExtractedFieldRecord.document_id == document_id).all()
    return {
        "document_id": document_id,
        "status": doc.status,
        "security_status": doc.security_status,
        "decision_counts": out.get("decision_counts", {"ACCEPT": 0, "SEND_FOR_REVIEW": 0, "ABSTAIN": 0}),
        "fields": [serialize_field(r) for r in rows],
    }


@router.get("/documents/{document_id}/results", dependencies=[Depends(get_current_principal)])
def get_document_results(
    document_id: str,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_principal),
):
    doc = db.query(DocumentRecord).filter(DocumentRecord.document_id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    authorize_document_access(doc, principal)
    rows = db.query(ExtractedFieldRecord).filter(ExtractedFieldRecord.document_id == document_id).all()
    fields = [serialize_field(r) for r in rows]
    counts = {
        "ACCEPT": sum(1 for f in fields if f["decision"] == "ACCEPT"),
        "SEND_FOR_REVIEW": sum(1 for f in fields if f["decision"] == "SEND_FOR_REVIEW"),
        "ABSTAIN": sum(1 for f in fields if f["decision"] == "ABSTAIN"),
        "QUARANTINED": sum(1 for f in fields if f["decision"] == "QUARANTINED"),
    }
    return {
        "document": serialize_document(doc),
        "decision_counts": counts,
        "raw_model_response": doc.raw_model_response,
        "fields": fields,
    }


@router.get("/documents/{document_id}/evidence", dependencies=[Depends(get_current_principal)])
def get_document_evidence(
    document_id: str,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_principal),
):
    doc = db.query(DocumentRecord).filter(DocumentRecord.document_id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    authorize_document_access(doc, principal)
    pages = (
        db.query(PageRecord)
        .filter(PageRecord.document_id == document_id)
        .order_by(PageRecord.page_number)
        .all()
    )
    fields = db.query(ExtractedFieldRecord).filter(ExtractedFieldRecord.document_id == document_id).all()

    evidence_items = []
    for f in fields:
        evs = json.loads(f.evidence_json or "[]")
        ver = json.loads(f.verification_json or "{}")
        crop_url: Optional[str] = None
        crop_path = ver.get("crop_image_path")
        if crop_path and Path(crop_path).exists():
            crop_url = f"/api/v1/documents/{document_id}/crops/{Path(crop_path).name}"
        evidence_items.append(
            {
                "field_id": f.field_id,
                "field_name": f.field_name,
                "value": f.value,
                "decision": f.decision,
                "overall_risk": f.overall_risk,
                "page_number": f.page_number,
                "independent_value": ver.get("independent_value"),
                "independent_agreement": ver.get("independent_agreement"),
                "native_reader_value": ver.get("native_reader_value"),
                "native_reader_agreement": ver.get("native_reader_agreement"),
                "ocr_value": ver.get("ocr_value"),
                "ocr_agreement": ver.get("ocr_agreement"),
                "ocr_engine": ver.get("ocr_engine"),
                "ocr_engine_version": ver.get("ocr_engine_version"),
                "ocr_text": ver.get("ocr_text", ""),
                "ocr_available": ver.get("ocr_available", False),
                "ocr_executed": ver.get("ocr_executed", False),
                "ocr_execution_status": ver.get("ocr_execution_status", "NOT_REQUESTED"),
                "ocr_error": ver.get("ocr_error"),
                "ocr_error_code": ver.get("ocr_error_code"),
                "ocr_source": ver.get("ocr_source"),
                "ocr_source_page": ver.get("ocr_source_page"),
                "ocr_source_crop_path": ver.get("ocr_source_crop_path"),
                "crop_value": ver.get("crop_value"),
                "crop_agreement": ver.get("crop_agreement"),
                "crop_url": crop_url,
                "evidence": evs,
            }
        )

    return {
        "document_id": document_id,
        "pages": [
            {
                "page_number": p.page_number,
                "width": p.width,
                "height": p.height,
                "quality_score": p.quality_score,
                "quality_grade": p.quality_grade,
                "image_url": f"/api/v1/documents/{document_id}/pages/{p.page_number}",
            }
            for p in pages
        ],
        "evidence_items": evidence_items,
    }
