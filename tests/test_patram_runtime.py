import base64
import json
import secrets
from unittest.mock import Mock, patch

import httpx
import pytest
from fastapi.testclient import TestClient

from backend import main
from backend.config import Settings
from backend.model.patram_client import ModelAdapterError
from backend.model.runtime import MODEL_ID, VERIFICATION_SECONDS, PatramRuntime
from backend.security import resource_controls
from backend.security.access_control import Principal, get_admin_principal


@pytest.fixture
def runtime():
    return PatramRuntime(Settings(
        _env_file=None, app_env="production", patram_mode="vllm_endpoint",
        patram_endpoint_url="https://gpu.example/v1/", patram_model_id=MODEL_ID,
        patram_api_key="", redis_url="",
    ))


def endpoint(fault=None):
    def handle(request):
        if request.method == "GET":
            assert request.url.path == "/v1/models"
            if fault == "auth":
                return httpx.Response(401)
            return httpx.Response(200, json={"data": [{"id": "different" if fault == "catalog" else MODEL_ID}]})
        assert request.url.path == "/v1/chat/completions"
        payload = json.loads(request.content)
        assert payload["model"] == MODEL_ID
        image, prompt = payload["messages"][1]["content"]
        assert base64.b64decode(image["image_url"]["url"].split(",")[1]).startswith(b"\x89PNG")
        assert "12345678" not in prompt["text"]
        assert "invoice_number" in prompt["text"]
        value = "99999999" if fault == "wrong" else "12345678"
        fields = [{"field_name": "invoice_number", "value": value}]
        content = "malformed" if fault == "schema" else json.dumps({"fields": fields})
        body = {"choices": [{"message": {"content": content}}]}
        if fault != "missing":
            body["model"] = "different" if fault == "different" else MODEL_ID
        return httpx.Response(200, json=body)

    original = httpx.Client
    return patch("backend.model.patram_client.httpx.Client",
                 side_effect=lambda **kwargs: original(transport=httpx.MockTransport(handle), **kwargs))


@pytest.mark.parametrize("fault", ["auth", "catalog", "different", "missing", "wrong", "schema"])
def test_inference_failure_never_activates(runtime, fault):
    with endpoint(fault), patch("backend.model.runtime.secrets.randbelow", return_value=2345678):
        assert runtime.verify()["state"] == "failed"
        assert runtime.status()["state"] == "failed"


@patch("backend.model.runtime.time")
def test_verification_expires_and_failure_invalidates(clock, runtime):
    clock.monotonic.return_value = 100.0
    assert runtime.status()["state"] == "unverified"
    with endpoint(), patch("backend.model.runtime.secrets.randbelow", return_value=2345678):
        assert runtime.readiness()["verdict"] == "READY"
        assert runtime.status()["state"] == "unverified"
        assert runtime.verify()["state"] == "active"
        clock.monotonic.return_value += VERIFICATION_SECONDS
        assert runtime.status()["state"] == "expired"
        assert runtime.verify()["state"] == "active"
    with endpoint("auth"), pytest.raises(ModelAdapterError):
        runtime.client.extract([], [])
    assert runtime.status()["state"] == "failed"


def test_remote_failure_cannot_be_masked_by_local_gpu(runtime):
    runtime.client.readiness.can_run_local_bf16 = True
    with endpoint("catalog"):
        assert runtime.readiness()["verdict"] == "ENDPOINT_NOT_READY"


def test_mock_and_invalid_url_never_submit_images(runtime):
    with patch("backend.model.patram_client.httpx.Client") as transport:
        runtime.settings.patram_endpoint_url = "http://gpu.example"
        assert runtime.verify()["state"] == "failed"
        runtime.settings.patram_mode = "mock_test_only"
        mock_runtime = PatramRuntime(runtime.settings)
        mock_runtime.client.readiness.can_run_local_bf16 = True
        assert mock_runtime.readiness()["verdict"] == "BLOCKED"
        assert mock_runtime.verify()["state"] == "blocked"
        transport.assert_not_called()


def test_admin_verification_is_visible_on_dashboard(runtime, monkeypatch):
    monkeypatch.setattr(main, "get_settings", lambda: runtime.settings)
    monkeypatch.setattr(resource_controls, "RATE_LIMITER", resource_controls.SlidingWindowLimiter())
    application = main.create_app()
    client = TestClient(application)
    route = "/api/v1/system/patram/verify"
    application.dependency_overrides[get_admin_principal] = lambda: Principal(
        subject="admin", role="administrator", auth_type="workspace",
    )
    with endpoint(), patch("backend.model.runtime.secrets.randbelow", return_value=2345678):
        assert client.post(route).json()["state"] == "active"
        status = client.get("/api/v1/system/status").json()["model"]
        assert status["verification"]["state"] == "active"
        assert "gpu.example" not in json.dumps(status)
        assert status["real_patram_inference"] is False
        assert client.post(route).status_code == 200
        assert client.post(route).status_code == 200
        assert client.post(route).status_code == 429


def test_no_api_key_cannot_run_configured_admin_check(runtime, monkeypatch):
    runtime.settings.admin_api_key = secrets.token_urlsafe(32)
    monkeypatch.setattr(main, "get_settings", lambda: runtime.settings)
    monkeypatch.setattr("backend.security.access_control.get_settings", lambda: runtime.settings)
    application = main.create_app()
    application.state.patram.verify = Mock()
    with TestClient(application) as client:
        response = client.post("/api/v1/system/patram/verify")
    assert response.status_code in (401, 403)
    application.state.patram.verify.assert_not_called()
