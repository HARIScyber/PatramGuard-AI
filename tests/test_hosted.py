import secrets
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from backend import hosted, main
from backend.config import Settings
from backend.security import resource_controls

ORIGIN = "https://workspace.test"
STATUS = "/api/v1/system/status"


@pytest.fixture
def settings(tmp_path, monkeypatch):
    config = Settings(
        _env_file=None, app_env="production", admin_api_key=secrets.token_urlsafe(36),
        workspace_password=secrets.token_urlsafe(36), redis_url="", cors_origins="",
        auth_failure_limit_per_minute=5, workspace_session_seconds=3600,
    )
    dist = tmp_path / "frontend" / "dist"
    dist.mkdir(parents=True)
    (dist / "index.html").write_text("Signed in", encoding="utf8")
    monkeypatch.setattr(hosted, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(hosted, "get_settings", lambda: config)
    monkeypatch.setattr(main, "get_settings", lambda: config)
    monkeypatch.setattr(resource_controls, "RATE_LIMITER", resource_controls.SlidingWindowLimiter())
    return config


@pytest.fixture
def client(settings):
    return TestClient(hosted.create_hosted_app(), base_url=ORIGIN, follow_redirects=False)


def login(client, password):
    return client.post("/workspace/login", data={"password": password}, headers={"Origin": ORIGIN})


def test_workspace_fails_closed(settings):
    for invalid in ("", "short", settings.admin_api_key, " " * 40, "x" * 257):
        settings.workspace_password = invalid
        with pytest.raises(RuntimeError, match="WORKSPACE_PASSWORD"):
            hosted.create_hosted_app()


def test_secrets_excluded_from_settings_output(settings):
    for value in (settings.workspace_password, settings.admin_api_key, settings.database_url):
        assert value not in repr(settings)
        assert value not in settings.model_dump_json()


def test_workspace_login_required(client, settings):
    assert client.get("/health").status_code == 200
    page = client.get("/")
    assert page.status_code == 200
    assert 'type="password"' in page.text
    assert "no-store" in page.headers["cache-control"]
    assert "www-authenticate" not in page.headers
    for path in (STATUS, "/docs", "/index.html", "/api/v1/documents"):
        denied = client.get(path)
        assert denied.status_code == 401
        assert denied.headers["x-workspace-login"] == "required"
        assert "www-authenticate" not in denied.headers
    denied = login(client, settings.admin_api_key)
    assert denied.status_code == 401
    assert settings.admin_api_key not in denied.text
    assert not client.cookies


def test_workspace_session_logout_and_replay(client, settings):
    response = login(client, settings.workspace_password)
    assert response.status_code == 303
    cookie = response.headers["set-cookie"].lower()
    for flag in ("secure", "httponly", "samesite=strict", "path=/", "max-age=3600"):
        assert flag in cookie
    assert "domain=" not in cookie
    original = client.cookies[hosted.COOKIE]
    assert client.get("/").text == "Signed in"
    assert client.get(STATUS).json()["workspace_login"] is True
    assert client.post("/api/v1/documents/upload").status_code == 403
    assert client.post("/workspace/logout", headers={"Origin": "https://other.test"}).status_code == 403
    assert client.post("/workspace/logout", headers={"Origin": ORIGIN}).status_code == 303
    assert not client.cookies
    client.cookies.set(hosted.COOKIE, original)
    assert client.get(STATUS).status_code == 401


def test_expired_session_requires_new_login(client, settings, monkeypatch):
    clock = Mock()
    clock.monotonic.return_value = 10
    monkeypatch.setattr(hosted, "time", clock)
    assert login(client, settings.workspace_password).status_code == 303
    clock.monotonic.return_value += settings.workspace_session_seconds
    assert client.get(STATUS).status_code == 401


def test_signin_request_limits(client, settings):
    path = "/workspace/login"
    assert client.post(path, data={"password": settings.workspace_password}).status_code == 403
    headers = {"Origin": ORIGIN}
    assert client.post(path, json={}, headers=headers).status_code == 415
    assert client.post(path, data={"password": "x" * 4096}, headers=headers).status_code == 413
    assert client.post(path, data={"password": ["a", "b"]}, headers=headers).status_code == 400
    for attempt in range(settings.auth_failure_limit_per_minute):
        assert login(client, str(attempt)).status_code == 401
    assert login(client, settings.workspace_password).status_code == 429
    assert not client.cookies
