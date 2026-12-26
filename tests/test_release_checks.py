from unittest.mock import Mock, patch

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import OperationalError

from backend import main
from backend.agents.security_agent import SecurityAgent
from backend.api import document_routes
from backend.config import Settings, get_settings
from backend.database import models
from backend.processing.ingestion import ValidationResult
from backend.schemas.models import SecurityStatus
from backend.security.access_control import Principal, get_current_principal
from backend.security.malware_scanner import MalwareScanResult
from scripts.check_deployment import verify_deployment

REVISION = "1" * 40


@pytest.fixture
def release(tmp_path, monkeypatch):
    settings = Settings(_env_file=None, storage_root=str(tmp_path), require_clamav=False, redis_url="")
    settings.ensure_storage_dirs()
    engine = create_engine(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    monkeypatch.setattr(models, "_ENGINE", engine)
    monkeypatch.setattr(models, "_SESSION_LOCAL", None)
    models.init_db()
    monkeypatch.setenv("RENDER_GIT_COMMIT", REVISION)
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    monkeypatch.setattr(main, "detect_ocr_engine", Mock(return_value=Mock(available=True)))
    app = main.create_app()
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_current_principal] = lambda: Principal(
        subject="release-test", role="user", auth_type="workspace",
    )
    try:
        yield TestClient(app), settings
    finally:
        engine.dispose()


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_postgres_driver_preserves_options(scheme):
    url = models.database_url(f"{scheme}://role@db.example:5432/documents?sslmode=require")
    assert url.drivername == "postgresql+psycopg"
    assert url.database == "documents"
    assert url.query["sslmode"] == "require"


def test_legacy_migration_can_run_twice(release):
    engine = models.get_engine()
    with engine.begin() as connection:
        connection.exec_driver_sql("ALTER TABLE documents DROP COLUMN execution_mode")
    models.init_db()
    models.init_db()
    assert "execution_mode" in {column["name"] for column in inspect(engine).get_columns("documents")}


def test_readiness_and_revision_redaction(release, monkeypatch):
    client, settings = release
    assert client.get("/ready").json() == {"status": "ready", "revision": REVISION}
    main.detect_ocr_engine.assert_called_once_with(settings.ocr_engine, settings.ocr_tesseract_command)
    monkeypatch.setenv("RENDER_GIT_COMMIT", "invalid-value")
    assert client.get("/ready").json() == {"status": "ready"}
    with patch.object(main, "get_engine", side_effect=OperationalError("private-db", {}, Exception())):
        failed = client.get("/ready")
        assert failed.status_code == 503
        assert failed.json() == {"status": "unavailable"}
        assert client.get("/health").status_code == 200
    (settings.storage_path / "uploads").rmdir()
    assert client.get("/ready").status_code == 503


def test_readiness_checks_ocr_and_mandatory_scanner(release):
    client, settings = release
    main.detect_ocr_engine.return_value.available = False
    assert client.get("/ready").status_code == 503
    main.detect_ocr_engine.return_value.available = True
    settings.require_clamav = True
    settings.clamav_command = "nonexistent-scanner-for-release-test"
    assert client.get("/ready").status_code == 503
    settings.enable_clamav = False
    with pytest.raises(RuntimeError, match="REQUIRE_CLAMAV"):
        settings.validate_runtime_security()


@pytest.mark.parametrize("status,expected", [("infected", 400), ("unavailable", 503), ("error", 503)])
def test_mandatory_scan_precedes_parsing_and_cleans_up(release, status, expected):
    client, settings = release
    settings.require_clamav = True
    result = MalwareScanResult(status=status, details="private scanner output")
    with patch.object(document_routes, "scan_file_with_clamav", return_value=result), patch.object(
        document_routes, "validate_upload",
    ) as parse:
        response = client.post("/api/v1/documents/upload", files={"file": ("invoice.pdf", b"test")})
    assert response.status_code == expected
    assert "private scanner output" not in response.text
    parse.assert_not_called()
    for folder in ("uploads", "quarantine"):
        assert not list((settings.storage_path / folder).iterdir())


def test_required_scan_fails_closed_on_reprocessing(release):
    _, settings = release
    settings.require_clamav = True
    with patch("backend.agents.security_agent.scan_file_with_clamav", return_value=MalwareScanResult("error", "")), \
         patch("backend.agents.security_agent.scan_file_with_yara", return_value=("unavailable", [])):
        result = SecurityAgent(settings).scan_file(settings.storage_path / "test.pdf", ValidationResult(valid=True))
    assert result.status == SecurityStatus.BLOCKED


@pytest.mark.parametrize("fault", ["basic", "anonymous", "outdated", "unavailable", None])
def test_public_deployment_verifier(fault):
    def handle(request):
        assert "authorization" not in request.headers
        if request.url.path == "/":
            if fault == "basic":
                return httpx.Response(401, headers={"WWW-Authenticate": "Basic"})
            return httpx.Response(200, text='<form action="/workspace/login"><input type="password"></form>')
        if request.url.path == "/api/v1/documents":
            return httpx.Response(200 if fault == "anonymous" else 401, headers={"X-Workspace-Login": "required"})
        assert request.url.path == "/ready"
        return httpx.Response(503 if fault == "unavailable" else 200, json={
            "status": "ready", "revision": "0" * 40 if fault == "outdated" else REVISION,
        })

    with httpx.Client(base_url="https://workspace.test", transport=httpx.MockTransport(handle)) as client:
        if fault:
            with pytest.raises(RuntimeError):
                verify_deployment(client, REVISION)
        else:
            verify_deployment(client, REVISION)
