"""FastAPI application entry point for PatramGuard AI."""

from __future__ import annotations

import os
import re
import shutil
import tempfile
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from backend.api import (
    auth_routes,
    document_routes,
    evaluation_routes,
    extraction_routes,
    review_routes,
    verification_routes,
)
from backend.config import get_settings
from backend.database.models import DocumentRecord, get_engine, init_db
from backend.verification.ocr_reader import detect_ocr_engine
from backend.model.patram_client import ModelAdapterError, PatramClient
from backend.processing.errors import DocumentProcessingError
from backend.security.resource_controls import ProcessingTimeoutError
from backend.utils.logging_utils import configure_safe_logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_safe_logging()
    settings = get_settings()
    settings.validate_runtime_security()
    settings.ensure_storage_dirs()
    init_db()
    yield


def create_app(*, app_lifespan=lifespan, credential_management: bool = True) -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.2.0",
        description="Agentic, Secure and Self-Verifying Document Intelligence System powered by BharatGen Patram 1.5 - 7B (with strict execution-mode separation).",
        lifespan=app_lifespan,
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(SQLAlchemyError)
    async def database_error_handler(request: Request, exc: SQLAlchemyError):
        return JSONResponse(
            status_code=503,
            content={"error_code": "DATABASE_UNAVAILABLE", "message": "Database operation failed."},
        )

    @app.exception_handler(ModelAdapterError)
    async def model_adapter_error_handler(request: Request, exc: ModelAdapterError):
        return JSONResponse(
            status_code=503,
            content={
                "error_code": exc.error_code,
                "message": str(exc),
                "details": exc.details,
                "silent_fallback": False,
                "model_state": exc.model_state,
            },
        )

    @app.exception_handler(DocumentProcessingError)
    async def document_processing_error_handler(request: Request, exc: DocumentProcessingError):
        return JSONResponse(
            status_code=exc.http_status,
            content={
                "error_code": exc.error_code,
                "message": exc.message,
                "details": exc.details,
            },
        )

    @app.exception_handler(ProcessingTimeoutError)
    async def processing_timeout_error_handler(request: Request, exc: ProcessingTimeoutError):
        return JSONResponse(
            status_code=504,
            content={
                "error_code": "PROCESSING_TIMEOUT",
                "message": "Document processing exceeded the configured time limit.",
                "details": {},
            },
        )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(document_routes.router)
    if credential_management:
        app.include_router(auth_routes.router)
    app.include_router(extraction_routes.router)
    app.include_router(verification_routes.router)
    app.include_router(review_routes.router)
    app.include_router(evaluation_routes.router)

    @app.get("/health", tags=["system"])
    def health():
        return {
            "status": "ok",
            "service": settings.app_name,
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }

    @app.get("/ready", tags=["system"])
    def ready():
        revision = os.getenv("RENDER_GIT_COMMIT", "")
        payload = {"status": "unavailable"}
        if re.fullmatch(r"[a-fA-F0-9]{40}", revision):
            payload["revision"] = revision.lower()
        try:
            with get_engine().connect() as connection:
                connection.execute(select(DocumentRecord.document_id).limit(0))
            with tempfile.TemporaryFile(dir=settings.storage_path / "uploads") as probe:
                probe.write(b"ready")
                probe.flush()
            ocr = detect_ocr_engine(settings.ocr_engine, settings.ocr_tesseract_command)
            scanner_ready = not settings.require_clamav or (
                settings.enable_clamav and shutil.which(settings.clamav_command)
            )
            if ocr.available and scanner_ready:
                payload["status"] = "ready"
        except (OSError, SQLAlchemyError):
            pass
        return JSONResponse(payload, status_code=200 if payload["status"] == "ready" else 503,
                            headers={"Cache-Control": "no-store"})

    @app.get("/api/v1/system/readiness", tags=["system"])
    def system_readiness():
        client = PatramClient(settings)
        endpoint_check = None
        if client.adapter.execution_mode.value == "real_patram_vllm":
            from backend.model.patram_client import VLLMEndpointAdapter

            if isinstance(client.adapter, VLLMEndpointAdapter):
                endpoint_check = client.adapter.check_endpoint_readiness()
        return {
            "service": settings.app_name,
            "execution_mode": client.adapter.execution_mode.value,
            "real_patram_inference": False,  # This route only checks readiness.
            "verdict": (
                "READY"
                if (endpoint_check and endpoint_check.get("ready")) or client.readiness.can_run_local_bf16
                else ("BLOCKED" if not client.readiness.real_patram_inference else "ENDPOINT_NOT_READY")
            ),
            "endpoint_readiness": endpoint_check,
            "blocker_reasons": client.readiness.blocker_reasons,
            "timestamp": datetime.utcnow().isoformat() + "Z",
        }

    @app.get("/api/v1/system/status", tags=["system"])
    def system_status():
        client = PatramClient(settings)
        yara_py = False
        try:
            import yara  # type: ignore  # noqa: F401
            yara_py = True
        except ImportError:
            pass
        presidio_ok = False
        try:
            import presidio_analyzer  # type: ignore  # noqa: F401
            presidio_ok = True
        except ImportError:
            pass
        pymupdf_ok = False
        try:
            import pymupdf  # type: ignore  # noqa: F401
            pymupdf_ok = True
        except ImportError:
            pass

        ocr_info = detect_ocr_engine(settings.ocr_engine, settings.ocr_tesseract_command)
        return {
            "workspace_login": not credential_management,
            "service": settings.app_name,
            "version": "0.2.0",
            "model": client.get_status(),
            "ocr": {
                "configured_engine": settings.ocr_engine,
                "available": ocr_info.available,
                "engine": ocr_info.engine,
                "version": ocr_info.version,
                "reason": ocr_info.reason,
            },
            "security_tools": {
                "clamav_cli": bool(shutil.which(settings.clamav_command)),
                "yara_python": yara_py,
                "presidio_analyzer": presidio_ok,
                "pymupdf": pymupdf_ok,
                "prompt_protection": settings.enable_prompt_protection,
                "pii_log_masking": settings.mask_pii_in_logs,
            },
            "thresholds": {
                "accept_risk_threshold": settings.accept_risk_threshold,
                "review_risk_threshold": settings.review_risk_threshold,
                "min_image_quality_score": settings.min_image_quality_score,
                "min_independent_agreement": settings.min_independent_agreement,
                "min_crop_agreement": settings.min_crop_agreement,
            },
            "storage": {
                "max_upload_size_mb": settings.max_upload_size_mb,
                "allowed_extensions": settings.allowed_extension_list,
                "retention_hours": settings.document_retention_hours,
            },
        }

    return app


app = create_app()
