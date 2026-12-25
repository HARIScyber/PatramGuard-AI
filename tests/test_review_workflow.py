"""Functional acceptance tests for authenticated review on isolated SQLite."""
import os
import secrets
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from backend.config import get_settings
from backend.database import models
from backend.main import app


@pytest.fixture
def isolated_storage(tmp_path, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "database_url", f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    monkeypatch.setattr(settings, "storage_root", str(tmp_path / "files"))
    monkeypatch.setattr(settings, "auth_bootstrap_admin_key", secrets.token_urlsafe(32))
    monkeypatch.setattr(settings, "patram_mode", "heuristic_test_only")
    monkeypatch.setattr(models, "_ENGINE", None)
    monkeypatch.setattr(models, "_SESSION_LOCAL", None)
    try:
        yield settings
    finally:
        if models._ENGINE is not None:
            models._ENGINE.dispose()


def test_authenticated_review_round_trip(isolated_storage, caplog):
    with TestClient(app) as client:
        def issue(role):
            response = client.post(
                "/api/v1/admin/credentials",
                headers={"X-Admin-Key": isolated_storage.auth_bootstrap_admin_key},
                json={"subject_id": f"demo-{role}", "role": role, "expires_in_seconds": 600},
            )
            assert response.status_code == 200
            return response.json()["token"]

        owner = {"X-API-Key": issue("user")}
        reviewer = {"X-Reviewer-Key": issue("reviewer")}
        pdf = Path(__file__).resolve().parents[1] / "datasets/demo/conflicting_invoice.pdf"
        upload = client.post("/api/v1/documents/upload", headers=owner,
                             files={"file": (pdf.name, pdf.read_bytes(), "application/pdf")})
        assert upload.status_code == 200
        doc = upload.json()
        assert doc["owner_id"] == "demo-user"
        url = "/api/v1/documents/" + doc["document_id"]
        result = client.post(url + "/extract", json={"task": "invoice_extraction"}, headers=owner)
        assert result.status_code == 200
        fields = result.json()["fields"]
        assert {f["value"] for f in fields if f["field_name"] == "total_amount"} == {"6400.00", "5900.00"}
        assert all(f["is_mock_model"] and f["verification"]["patram_value"] is None for f in fields)
        if os.getenv("PG_VALIDATE_CPU") == "1":
            assert all(f["verification"]["ocr_executed"] for f in fields)
            assert any(f["verification"]["ocr_value"] for f in fields)
        pending = client.get("/api/v1/reviews?status=PENDING", headers=reviewer).json()["reviews"]
        assert all(row["evidence"] for row in pending)
        assert any(row["verification"]["contradiction_details"] for row in pending)
        targets = [next(row for row in pending if row["field_name"] == name and row["model_value"] == value)
                   for name, value in [("total_amount", "6400.00"), ("invoice_number", "INV-2026-0991"),
                                       ("due_date", "10/11/2026")]]
        for item, action in zip(targets, ("correct", "accept", "reject")):
            response = client.post("/api/v1/reviews/" + item["review_id"] + "/decision",
                                   headers=reviewer, json={"action": action, "corrected_value": "5900.00"})
            assert response.status_code == 200
        resolved = client.get("/api/v1/reviews?status=RESOLVED", headers=reviewer).json()["reviews"]
        assert len(resolved) == 3
        assert all(row["reviewer_name"] == "demo-reviewer" and row["reviewed_at"] for row in resolved)
        actions = {row["reviewer_action"]: row for row in resolved}
        assert actions["correct"]["model_value"] == "6400.00"
        assert actions["correct"]["reviewer_value"] == "5900.00"
        assert actions["accept"]["reviewer_value"] == "INV-2026-0991"
        assert actions["reject"]["reviewer_value"] is None
        history = client.get(url, headers=owner).json()["audit_trail"]
        assert [row["stage"] for row in history] == [
            "file_security_scan", "document_understanding_preprocessing", "prompt_injection_scan",
            "information_extraction", "independent_and_crop_verification", "risk_scoring", "decision_policy",
            "review_decision", "review_decision", "review_decision",
        ]
        assert all(key not in caplog.text for key in [*owner.values(), *reviewer.values()])


def test_database_failure_returns_service_status(isolated_storage, monkeypatch):
    with TestClient(app) as client:
        def unavailable():
            raise OperationalError("test statement", {}, RuntimeError("test storage error"))

        monkeypatch.setattr(models, "get_session_factory", unavailable)
        response = client.get("/api/v1/documents")
        assert response.status_code == 503
        assert response.json() == {"error_code": "DATABASE_UNAVAILABLE", "message": "Database operation failed."}


def test_native_invoice_with_configured_ocr(isolated_storage):
    pdf = Path(__file__).resolve().parents[1] / "datasets/demo/clean_invoice.pdf"
    with TestClient(app) as client:
        upload = client.post("/api/v1/documents/upload?auto_process=true&task=invoice_extraction",
                             files={"file": (pdf.name, pdf.read_bytes(), "application/pdf")})
        assert upload.status_code == 200
        fields = client.get("/api/v1/documents/" + upload.json()["document_id"] + "/results").json()["fields"]
    values = {row["field_name"]: row["value"] for row in fields}
    assert values == {
        "invoice_number": "INV-2026-0412", "invoice_date": "15/11/2026", "due_date": "15/12/2026",
        "subtotal": "10000.00", "tax_amount": "1800.00", "total_amount": "11800.00",
        "vendor_name": "BharatTech Document Systems Pvt Ltd", "customer_name": "Meridian Analytics India LLP",
        "gstin": "29ABCDE1234F1Z5", "email": "accounts@meridian.example.com",
        "phone": "+91 9876543210", "address": "42 MG Road, Bengaluru, Karnataka 560001",
    }
    assert len(fields) == len(values)
    for row in fields:
        check = row["verification"]
        assert check["evidence_grounded"] and row["evidence"][0]["bbox"]
        if row["decision"] == "ACCEPT":
            assert check["ocr_executed"] and check["ocr_value"] and not check["disagreement"]
            assert check["verification_status"] == "VERIFIED"
        if os.getenv("PG_VALIDATE_CPU") == "1":
            assert check["ocr_executed"] and check["ocr_engine"].startswith("rapidocr_onnxruntime:")
            if row["field_name"] == "total_amount":
                assert check["ocr_value"] == "11800.00"
                assert row["decision"] == "ACCEPT"


def test_required_distributed_controls_need_a_configured_service(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "require_distributed_controls", True)
    monkeypatch.setattr(settings, "redis_url", "")
    with pytest.raises(RuntimeError, match="REDIS_URL"):
        settings.validate_runtime_security()
