"""Safe local tests for the standalone inference service; no model is loaded."""

from __future__ import annotations

import base64

from fastapi.testclient import TestClient

from inference_service.app import create_app
from inference_service.config import InferenceServiceSettings


def _client() -> TestClient:
    return TestClient(create_app(InferenceServiceSettings(mode="disabled", service_api_key="service-test-key")))


def test_health_does_not_load_model() -> None:
    with _client() as client:
        response = client.get("/health", headers={"X-Request-ID": "test-request-1"})
    assert response.status_code == 200
    assert response.json()["state"] == "STARTING"
    assert response.headers["X-Request-ID"] == "test-request-1"


def test_readiness_reports_disabled_service_without_model_claim() -> None:
    with _client() as client:
        response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["detail"]["state"] == "UNAVAILABLE"


def test_models_requires_service_authentication() -> None:
    with _client() as client:
        assert client.get("/v1/models").status_code == 401
        response = client.get("/v1/models", headers={"Authorization": "Bearer service-test-key"})
    assert response.status_code == 200
    assert response.json()["data"][0]["id"] == "bharatgenai/Patram1.5-7B"


def test_chat_rejects_remote_image_urls_and_missing_images() -> None:
    headers = {"Authorization": "Bearer service-test-key"}
    with _client() as client:
        missing = client.post(
            "/v1/chat/completions",
            headers=headers,
            json={"model": "bharatgenai/Patram1.5-7B", "messages": [{"role": "user", "content": "read this"}]},
        )
        remote = client.post(
            "/v1/chat/completions",
            headers=headers,
            json={
                "model": "bharatgenai/Patram1.5-7B",
                "messages": [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "https://example.invalid/file.png"}}, {"type": "text", "text": "read"}]}],
            },
        )
    assert missing.status_code == 422
    assert remote.status_code == 422


def test_chat_rejects_wrong_model_before_inference() -> None:
    image_data = base64.b64encode(b"not-an-image").decode("ascii")
    with _client() as client:
        response = client.post(
            "/v1/chat/completions",
            headers={"Authorization": "Bearer service-test-key"},
            json={
                "model": "wrong-model",
                "messages": [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_data}"}}, {"type": "text", "text": "read"}]}],
            },
        )
    assert response.status_code == 404
