"""Identity isolation and runtime resource-control regression tests."""

from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch
from datetime import datetime, timedelta
import time

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.config import Settings
from backend.database.models import Base
from backend.main import app
from backend.security.access_control import Principal, authorize_document_access
from backend.security.access_control import _authenticate
from backend.security.credentials import issue_credential, rotate_credential, set_user_status
from backend.security.resource_controls import (
    SlidingWindowLimiter,
    document_job,
    enforce_rate_limit,
)
from backend.api.review_routes import _authorize_review_item


def _session():
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_document_owner_is_required_for_non_admin_access() -> None:
    owned = SimpleNamespace(owner_id="user-a")
    authorize_document_access(owned, Principal("user-a", "user", "api_key"))

    with pytest.raises(HTTPException) as denied:
        authorize_document_access(owned, Principal("user-b", "user", "api_key"))
    assert denied.value.status_code == 404

    authorize_document_access(owned, Principal("admin", "administrator", "admin_key"))


def test_reviewer_assignment_blocks_other_reviewer() -> None:
    item = SimpleNamespace(assigned_reviewer_id="reviewer-a")
    _authorize_review_item(item, Principal("reviewer-a", "reviewer", "reviewer_key"))

    with pytest.raises(HTTPException) as denied:
        _authorize_review_item(item, Principal("reviewer-b", "reviewer", "reviewer_key"))
    assert denied.value.status_code == 404


def test_sliding_window_limit_rejects_excess_requests() -> None:
    limiter = SlidingWindowLimiter()
    assert limiter.allow("test-user", limit=1, window_seconds=60)
    assert limiter.allow("test-user", limit=1, window_seconds=60) is False


def test_document_job_rejects_when_admission_capacity_is_full() -> None:
    settings = Settings(max_concurrent_document_jobs=1, max_queue_length=0)
    with document_job(settings):
        with pytest.raises(HTTPException) as rejected:
            with document_job(settings):
                pass
    assert rejected.value.status_code == 429
    assert rejected.value.detail["error_code"] == "QUEUE_FULL"


def test_credential_is_hashed_and_supports_expiry_revocation_rotation() -> None:
    db = _session()
    settings = Settings(app_env="production")
    first, first_token = issue_credential(
        db,
        user_id="lifecycle-user",
        role="user",
        expires_in_seconds=3600,
        label="test",
    )
    assert first_token not in first.token_hash
    principal = _authenticate(first_token, "user", settings, db)
    assert principal.subject == "lifecycle-user"
    assert principal.credential_id == first.credential_id

    first.expires_at = datetime.utcnow() - timedelta(seconds=1)
    db.commit()
    with pytest.raises(HTTPException) as expired:
        _authenticate(first_token, "user", settings, db)
    assert expired.value.status_code == 401

    second, second_token = issue_credential(
        db,
        user_id="lifecycle-user",
        role="user",
        expires_in_seconds=3600,
    )
    set_user_status(db, db.query(type(second.user)).filter_by(user_id="lifecycle-user").one(), "disabled")
    with pytest.raises(HTTPException):
        _authenticate(second_token, "user", settings, db)

    db.query(type(second.user)).filter_by(user_id="lifecycle-user").one().status = "active"
    db.commit()
    rotated, rotated_token = rotate_credential(db, second)
    assert rotated.credential_id != second.credential_id
    with pytest.raises(HTTPException):
        _authenticate(second_token, "user", settings, db)
    assert _authenticate(rotated_token, "user", settings, db).credential_id == rotated.credential_id


def test_redis_outage_falls_back_only_when_allowed() -> None:
    settings = Settings(redis_url="redis://unavailable", require_distributed_controls=False)
    with patch("backend.security.resource_controls._create_redis_client", side_effect=ConnectionError("down")):
        enforce_rate_limit("fallback-user", 1, 60, "limited", settings=settings)

    strict = Settings(redis_url="redis://unavailable", require_distributed_controls=True)
    with patch("backend.security.resource_controls._create_redis_client", side_effect=ConnectionError("down")):
        with pytest.raises(HTTPException) as unavailable:
            enforce_rate_limit("strict-user", 1, 60, "limited", settings=strict)
    assert unavailable.value.status_code == 503
    assert unavailable.value.detail["error_code"] == "DISTRIBUTED_CONTROL_UNAVAILABLE"


class _FakeRedis:
    def __init__(self) -> None:
        self.rate_calls = 0

    def ping(self):
        return True

    def eval(self, script, _numkeys, *_args):
        if "ZREMRANGEBYSCORE" in script:
            self.rate_calls += 1
            return 1 if self.rate_calls == 1 else 0
        return 1


def test_redis_rate_limit_is_shared_by_backend_calls() -> None:
    fake = _FakeRedis()
    settings = Settings(redis_url="redis://fake", require_distributed_controls=True)
    with patch("backend.security.resource_controls._create_redis_client", return_value=fake):
        enforce_rate_limit("shared-user", 1, 60, "limited", settings=settings)
        with pytest.raises(HTTPException) as rejected:
            enforce_rate_limit("shared-user", 1, 60, "limited", settings=settings)
    assert rejected.value.status_code == 429


def test_local_job_limit_is_per_user() -> None:
    settings = Settings(
        max_concurrent_document_jobs=2,
        max_queue_length=0,
        max_concurrent_jobs_per_user=1,
        max_queue_jobs_per_user=0,
    )
    with document_job(settings, "user-a"):
        with document_job(settings, "user-b"):
            pass
        with pytest.raises(HTTPException) as rejected:
            with document_job(settings, "user-a"):
                pass
    assert rejected.value.status_code == 429


def test_admin_api_issues_opaque_credential_used_by_document_api() -> None:
    pdf_path = Path(__file__).resolve().parent.parent / "datasets" / "demo" / "clean_invoice.pdf"
    bootstrap = Settings(auth_bootstrap_admin_key="bootstrap-admin")
    with TestClient(app) as client:
        with patch("backend.security.access_control.get_settings", return_value=bootstrap):
            issued = client.post(
                "/api/v1/admin/credentials",
                headers={"X-Admin-Key": "bootstrap-admin"},
                json={
                    "subject_id": "api-lifecycle-user",
                    "role": "user",
                    "expires_in_seconds": 3600,
                    "label": "integration-test",
                },
            )
        assert issued.status_code == 200
        token = issued.json()["token"]
        credential_id = issued.json()["credential"]["credential_id"]
        assert token.startswith("pg_")
        with patch("backend.security.access_control.get_settings", return_value=bootstrap):
            listed = client.get("/api/v1/admin/credentials", headers={"X-Admin-Key": "bootstrap-admin"})
        assert listed.status_code == 200
        assert token not in listed.text

        with pdf_path.open("rb") as handle:
            uploaded = client.post(
                "/api/v1/documents/upload",
                headers={"X-API-Key": token},
                files={"file": ("clean_invoice.pdf", handle, "application/pdf")},
            )
        assert uploaded.status_code == 200
        document_id = uploaded.json()["document_id"]
        assert client.get(f"/api/v1/documents/{document_id}", headers={"X-API-Key": token}).status_code == 200
        assert client.get(f"/api/v1/documents/{document_id}", headers={"X-API-Key": "invalid-token"}).status_code == 401

        with patch("backend.security.access_control.get_settings", return_value=bootstrap):
            assert client.delete(
                f"/api/v1/documents/{document_id}",
                headers={"X-Admin-Key": "bootstrap-admin"},
            ).status_code == 200
            revoked = client.post(
                f"/api/v1/admin/credentials/{credential_id}/revoke",
                headers={"X-Admin-Key": "bootstrap-admin"},
            )
        assert revoked.status_code == 200


def test_processing_queue_wait_times_out() -> None:
    settings = Settings(
        max_concurrent_document_jobs=1,
        max_queue_length=1,
        max_concurrent_jobs_per_user=1,
        max_queue_jobs_per_user=1,
        max_processing_seconds=1,
    )
    with document_job(settings, "timeout-user"):
        started = time.perf_counter()
        with pytest.raises(HTTPException) as rejected:
            with document_job(settings, "timeout-user"):
                pass
    assert rejected.value.status_code == 503
    assert rejected.value.detail["error_code"] == "PROCESSING_TIMEOUT"
    assert time.perf_counter() - started >= 1


def test_reviewer_name_comes_from_authenticated_credential() -> None:
    pdf_path = Path(__file__).resolve().parent.parent / "datasets" / "demo" / "conflicting_invoice.pdf"
    with TestClient(app) as client:
        with pdf_path.open("rb") as handle:
            uploaded = client.post(
                "/api/v1/documents/upload?auto_process=true&task=invoice_extraction",
                files={"file": ("conflicting_invoice.pdf", handle, "application/pdf")},
            )
        assert uploaded.status_code == 200
        document_id = uploaded.json()["document_id"]
        reviews = client.get("/api/v1/reviews?status=PENDING").json()["reviews"]
        review = next(item for item in reviews if item["document_id"] == document_id)
        with patch(
            "backend.security.access_control.get_settings",
            return_value=Settings(reviewer_api_key="review-secret", reviewer_user_id="bound-reviewer"),
        ):
            response = client.post(
                f"/api/v1/reviews/{review['review_id']}/decision",
                headers={"X-Reviewer-Key": "review-secret"},
                json={
                    "action": "accept",
                    "reviewer_name": "spoofed-body-name",
                    "notes": "credential binding test",
                },
            )
        assert response.status_code == 200
        assert response.json()["reviewer_name"] == "bound-reviewer"
        assert client.delete(f"/api/v1/documents/{document_id}").status_code == 200
