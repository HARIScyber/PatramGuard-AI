"""Extraction route running the PatramGuard orchestrator or extraction stage."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.agents.orchestrator import PatramGuardOrchestrator
from backend.config import Settings, get_settings
from backend.model.runtime import get_patram_client
from backend.database.models import DocumentRecord, ExtractedFieldRecord, get_db
from backend.database.repository import save_pipeline_result, serialize_document, serialize_field
from backend.processing.ingestion import validate_upload
from backend.schemas.models import ExtractRequest
from backend.security.access_control import Principal, authorize_document_access, get_current_principal
from backend.security.resource_controls import document_job, enforce_processing_rate

router = APIRouter(prefix="/api/v1", tags=["extraction"])


@router.post("/documents/{document_id}/extract", dependencies=[Depends(get_current_principal)])
def extract_document(
    document_id: str,
    request: Optional[ExtractRequest] = None,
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

    req = request or ExtractRequest()
    raw = file_path.read_bytes()
    validation = validate_upload(doc.filename, raw, settings)
    enforce_processing_rate(principal.credential_id or principal.subject, settings)
    with document_job(settings, principal.subject):
        orchestrator = PatramGuardOrchestrator(settings=settings, patram_client=patram_client)
        out = orchestrator.run_pipeline(
            document_id=doc.document_id,
            file_path=file_path,
            validation=validation,
            task=req.task,
            question=req.question,
            requested_fields=req.requested_fields,
        )
    save_pipeline_result(db, doc, out, task=req.task.value)

    rows = db.query(ExtractedFieldRecord).filter(ExtractedFieldRecord.document_id == document_id).all()
    return {
        "document": serialize_document(doc),
        "decision_counts": out.get("decision_counts", {"ACCEPT": 0, "SEND_FOR_REVIEW": 0, "ABSTAIN": 0}),
        "raw_model_response": out.get("raw_model_response", ""),
        "audit_steps": out.get("audit_steps", []),
        "fields": [serialize_field(r) for r in rows],
    }
