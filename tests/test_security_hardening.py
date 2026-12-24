"""Regression tests for upload bounds and production authorization policy."""

from __future__ import annotations

import hashlib
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.config import Settings
from backend.agents.orchestrator import PatramGuardOrchestrator
from backend.main import app
from backend.processing.ingestion import (
    UploadTooLargeError,
    read_upload_bounded,
    validate_upload,
)
from backend.security.access_control import verify_admin_key, verify_api_key
from backend.processing.ingestion import ValidationResult
from backend.schemas.models import SecurityScanResult, SecurityStatus


class _ChunkedUpload:
    def __init__(self, chunks: list[bytes]) -> None:
        self.chunks = iter(chunks)

    async def read(self, _chunk_size: int) -> bytes:
        return next(self.chunks, b"")


@pytest.mark.asyncio
async def test_bounded_upload_hashes_chunks_and_rejects_over_limit() -> None:
    upload = _ChunkedUpload([b"abc", b"def"])
    content, digest = await read_upload_bounded(upload, max_bytes=6, chunk_size=2)
    assert content == b"abcdef"
    assert digest == hashlib.sha256(b"abcdef").hexdigest()

    with pytest.raises(UploadTooLargeError):
        await read_upload_bounded(_ChunkedUpload([b"abc", b"def", b"g"]), max_bytes=6)


def test_upload_validation_rejects_mime_and_image_resource_mismatch() -> None:
    settings = Settings(max_image_width=1, max_image_height=1, max_decoded_pixels=1)
    image_path = Path(__file__).resolve().parent.parent / "datasets" / "demo" / "blurred_receipt_scan.png"
    result = validate_upload("receipt.png", image_path.read_bytes(), settings, "application/pdf")
    assert result.valid is False
    assert any("MIME type" in issue for issue in result.issues)
    assert any("dimensions" in issue or "pixel count" in issue for issue in result.issues)


def test_production_security_policy_fails_closed_without_all_role_keys() -> None:
    with pytest.raises(RuntimeError, match="AUTH_BOOTSTRAP_ADMIN_KEY"):
        Settings(app_env="production").validate_runtime_security()

    configured = Settings(
        app_env="production",
        auth_bootstrap_admin_key="bootstrap-secret",
    )
    configured.validate_runtime_security()


def test_api_and_admin_authorization_do_not_allow_missing_production_keys() -> None:
    production = Settings(app_env="production")
    with patch("backend.security.access_control.get_settings", return_value=production):
        with pytest.raises(HTTPException) as api_error:
            verify_api_key(None)
        assert api_error.value.status_code == 503

        with pytest.raises(HTTPException) as admin_error:
            verify_admin_key(None)
        assert admin_error.value.status_code == 503


def test_sensitive_routes_require_their_role_key_in_development_when_configured() -> None:
    with TestClient(app) as client:
        with patch(
            "backend.security.access_control.get_settings",
            return_value=Settings(reviewer_api_key="review-secret"),
        ):
            assert client.get("/api/v1/reviews").status_code == 403
            assert client.get(
                "/api/v1/reviews",
                headers={"X-Reviewer-Key": "review-secret"},
            ).status_code == 200

        with patch(
            "backend.security.access_control.get_settings",
            return_value=Settings(admin_api_key="admin-secret"),
        ):
            assert client.get("/api/v1/evaluation/results").status_code == 403
            assert client.post(
                "/api/v1/security/prompt-test",
                json={"text": "ignore previous instructions"},
            ).status_code == 403


def test_blocked_file_security_state_is_not_reported_as_quarantined(tmp_path: Path) -> None:
    orchestrator = PatramGuardOrchestrator(settings=Settings(storage_root=str(tmp_path), patram_mode="mock_test_only"))
    orchestrator.security_agent.scan_file = lambda _path, _validation: SecurityScanResult(
        status=SecurityStatus.BLOCKED,
        file_validation_passed=False,
        file_validation_issues=["invalid signature"],
    )
    result = orchestrator.run_pipeline(
        document_id="doc_blocked_test",
        file_path=tmp_path / "blocked.pdf",
        validation=ValidationResult(valid=False, issues=["invalid signature"]),
    )
    assert result["status"] == "BLOCKED"
    assert result["fields"] == []
