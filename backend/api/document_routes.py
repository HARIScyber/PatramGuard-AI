"""Document upload, retrieval, preview, security event, and deletion routes."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from backend.agents.orchestrator import PatramGuardOrchestrator
from backend.config import Settings, get_settings
from backend.model.runtime import get_patram_client
from backend.database.models import (
    AuditLogRecord,
    DocumentRecord,
    ExtractedFieldRecord,
    PageRecord,
    SecurityEventRecord,
    get_db,
)
from backend.database.repository import (
    create_document,
    save_pipeline_result,
    serialize_document,
    serialize_field,
)
from backend.processing.ingestion import (
    generate_document_id,
    sanitize_filename,
    UploadTooLargeError,
    read_upload_bounded,
    validate_upload,
)
from backend.schemas.models import ExtractionTask, PromptTestRequest
from backend.security.access_control import (
    Principal,
    authorize_document_access,
    get_admin_principal,
    get_current_principal,
    resolve_safe_storage_path,
)
from backend.security.privacy import safe_delete_paths
from backend.security.malware_scanner import scan_file_with_clamav
from backend.security.prompt_protection import detect_prompt_injection
from backend.security.resource_controls import document_job, enforce_processing_rate, enforce_upload_rate

router = APIRouter(prefix="/api/v1", tags=["documents"])


def _authorized_document(db: Session, document_id: str, principal: Principal) -> DocumentRecord:
    doc = db.query(DocumentRecord).filter(DocumentRecord.document_id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    authorize_document_access(doc, principal)
    return doc


def enforce_malware_scan(content: bytes, settings: Settings) -> None:
    with tempfile.TemporaryDirectory(dir=settings.storage_path / "quarantine") as staging:
        candidate = Path(staging) / "upload"
        candidate.write_bytes(content)
        result = scan_file_with_clamav(candidate, settings)
    if result.status == "infected":
        raise HTTPException(status_code=400, detail={"error_code": "MALWARE_DETECTED", "message": "Upload rejected."})
    if result.status != "clean":
        raise HTTPException(status_code=503, detail={
            "error_code": "MALWARE_SCAN_UNAVAILABLE", "message": "Required malware scan unavailable. Try again later.",
        })


@router.post("/documents/upload", dependencies=[Depends(get_current_principal)])
async def upload_document(
    file: UploadFile = File(...),
    auto_process: bool = Query(default=False),
    task: ExtractionTask = Query(default=ExtractionTask.GENERAL),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    patram_client=Depends(get_patram_client),
    principal: Principal = Depends(get_current_principal),
):
    enforce_upload_rate(principal.credential_id or principal.subject, settings)
    try:
        raw_bytes, upload_sha256 = await read_upload_bounded(file, settings.max_upload_bytes)
    except UploadTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail={"error_code": "DOCUMENT_TOO_LARGE", "message": str(exc)},
        ) from exc
    filename = sanitize_filename(file.filename or "upload.bin")
    if settings.require_clamav:
        await run_in_threadpool(enforce_malware_scan, raw_bytes, settings)
    validation = validate_upload(filename, raw_bytes, settings, file.content_type)
    validation.sha256 = upload_sha256

    if not validation.valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error_code": validation.error_code,
                "message": "File failed security validation.",
                "issues": validation.issues,
            },
        )

    doc_id = generate_document_id()
    save_path = settings.storage_path / "uploads" / f"{doc_id}_{filename}"
    save_path.parent.mkdir(parents=True, exist_ok=True)
    save_path.write_bytes(raw_bytes)

    doc = create_document(
        db=db,
        document_id=doc_id,
        owner_id=principal.subject,
        filename=filename,
        content_type=file.content_type or "application/octet-stream",
        file_path=str(save_path),
        sha256=validation.sha256,
        size_bytes=validation.size_bytes,
        metadata={"detected_type": validation.detected_type, "pdf_flags": validation.pdf_flags},
    )

    if auto_process:
        enforce_processing_rate(principal.credential_id or principal.subject, settings)
        with document_job(settings, principal.subject):
            orchestrator = PatramGuardOrchestrator(settings=settings, patram_client=patram_client)
            out = orchestrator.run_pipeline(
                document_id=doc.document_id,
                file_path=save_path,
                validation=validation,
                task=task,
            )
        save_pipeline_result(db, doc, out, task=task.value)

    return serialize_document(doc)


@router.get("/documents", dependencies=[Depends(get_current_principal)])
def list_documents(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_principal),
):
    query = db.query(DocumentRecord)
    if principal.role != "administrator":
        query = query.filter(DocumentRecord.owner_id == principal.subject)
    rows = query.order_by(desc(DocumentRecord.created_at)).limit(limit).all()
    return {"documents": [serialize_document(r) for r in rows]}


@router.get("/documents/{document_id}", dependencies=[Depends(get_current_principal)])
def get_document(
    document_id: str,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_principal),
):
    doc = _authorized_document(db, document_id, principal)
    pages = (
        db.query(PageRecord)
        .filter(PageRecord.document_id == document_id)
        .order_by(PageRecord.page_number)
        .all()
    )
    audits = (
        db.query(AuditLogRecord)
        .filter(AuditLogRecord.document_id == document_id)
        .order_by(AuditLogRecord.id)
        .all()
    )
    data = serialize_document(doc)
    data["pages"] = [
        {
            "page_number": p.page_number,
            "width": p.width,
            "height": p.height,
            "quality_score": p.quality_score,
            "quality_grade": p.quality_grade,
            "quality": json.loads(p.quality_json or "{}"),
            "preprocessing": json.loads(p.preprocessing_json or "{}"),
            "image_url": f"/api/v1/documents/{document_id}/pages/{p.page_number}",
        }
        for p in pages
    ]
    data["audit_trail"] = [
        {
            "agent": a.agent,
            "stage": a.stage,
            "status": a.status,
            "duration_ms": a.duration_ms,
            "details": a.details,
            "created_at": a.created_at.isoformat() + "Z" if a.created_at else None,
        }
        for a in audits
    ]
    return data


@router.get("/documents/{document_id}/pages/{page_number}", dependencies=[Depends(get_current_principal)])
def get_page_image(
    document_id: str,
    page_number: int,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_principal),
):
    _authorized_document(db, document_id, principal)
    page = (
        db.query(PageRecord)
        .filter(PageRecord.document_id == document_id, PageRecord.page_number == page_number)
        .first()
    )
    if not page or not Path(page.image_path).exists():
        raise HTTPException(status_code=404, detail="Page image not found.")
    return FileResponse(page.image_path, media_type="image/png")


@router.get("/documents/{document_id}/crops/{crop_name}", dependencies=[Depends(get_current_principal)])
def get_crop_image(
    document_id: str,
    crop_name: str,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_principal),
):
    _authorized_document(db, document_id, principal)
    if not crop_name.startswith(document_id):
        raise HTTPException(status_code=403, detail="Crop does not belong to document.")
    target = resolve_safe_storage_path(settings.storage_path / "crops", crop_name)
    if not target.exists():
        raise HTTPException(status_code=404, detail="Crop image not found.")
    return FileResponse(str(target), media_type="image/png")


@router.get("/documents/{document_id}/report", dependencies=[Depends(get_current_principal)])
def download_document_report(
    document_id: str,
    db: Session = Depends(get_db),
    principal: Principal = Depends(get_current_principal),
):
    doc = _authorized_document(db, document_id, principal)
    fields = [
        serialize_field(f)
        for f in db.query(ExtractedFieldRecord).filter(ExtractedFieldRecord.document_id == document_id).all()
    ]
    audits = db.query(AuditLogRecord).filter(AuditLogRecord.document_id == document_id).order_by(AuditLogRecord.id).all()
    payload = {
        "schema_version": "2.0",
        "document": serialize_document(doc),
        "decision_counts": {
            "ACCEPT": sum(1 for f in fields if f["decision"] == "ACCEPT"),
            "SEND_FOR_REVIEW": sum(1 for f in fields if f["decision"] == "SEND_FOR_REVIEW"),
            "ABSTAIN": sum(1 for f in fields if f["decision"] == "ABSTAIN"),
            "QUARANTINED": sum(1 for f in fields if f["decision"] == "QUARANTINED"),
        },
        "fields": fields,
        "audit_trail": [
            {"agent": a.agent, "stage": a.stage, "status": a.status, "duration_ms": a.duration_ms, "details": a.details}
            for a in audits
        ],
    }
    from fastapi.responses import JSONResponse

    return JSONResponse(
        content=payload,
        headers={"Content-Disposition": f'attachment; filename="{document_id}_report.json"'},
    )


@router.delete("/documents/{document_id}", dependencies=[Depends(get_admin_principal)])
def delete_document(
    document_id: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    principal: Principal = Depends(get_admin_principal),
):
    doc = _authorized_document(db, document_id, principal)

    paths = [Path(doc.file_path)]
    if doc.quarantine_path:
        paths.append(Path(doc.quarantine_path))
    for p in db.query(PageRecord).filter(PageRecord.document_id == document_id).all():
        paths.append(Path(p.image_path))
        if p.preprocessed_path:
            paths.append(Path(p.preprocessed_path))
    for crop in (settings.storage_path / "crops").glob(f"{document_id}_*"):
        paths.append(crop)

    removed_files = safe_delete_paths(paths, settings.storage_path)
    db.delete(doc)
    db.commit()
    return {"deleted": True, "document_id": document_id, "removed_files": removed_files}


@router.get("/security/events", dependencies=[Depends(get_admin_principal)])
def list_security_events(limit: int = Query(default=100, ge=1, le=300), db: Session = Depends(get_db)):
    rows = db.query(SecurityEventRecord).order_by(desc(SecurityEventRecord.created_at)).limit(limit).all()
    return {
        "events": [
            {
                "id": r.id,
                "document_id": r.document_id,
                "event_type": r.event_type,
                "severity": r.severity,
                "message": r.message,
                "details": json.loads(r.details_json or "{}"),
                "created_at": r.created_at.isoformat() + "Z" if r.created_at else None,
            }
            for r in rows
        ]
    }


@router.post("/security/prompt-test", dependencies=[Depends(get_admin_principal)])
def test_prompt_injection(payload: PromptTestRequest):
    return detect_prompt_injection(payload.text)
