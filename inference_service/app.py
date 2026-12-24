"""Authenticated standalone Patram inference service.

The model is never loaded at import time. Set ``PATRAM_SERVICE_MODE=local``
explicitly on an authorized GPU host before calling ``/readyz``.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import hmac
import io
import uuid
from typing import Any, Dict, List, Literal, Optional

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from inference_service.config import InferenceServiceSettings
from inference_service.runtime import PatramRuntime, RuntimeErrorResponse


class ImageURL(BaseModel):
    url: str = Field(min_length=1)


class ContentPart(BaseModel):
    type: Literal["text", "image_url"]
    text: Optional[str] = Field(default=None, max_length=12_000)
    image_url: Optional[ImageURL] = None


class Message(BaseModel):
    role: Literal["user", "system"]
    content: str | List[ContentPart]


class ChatCompletionRequest(BaseModel):
    model: str = Field(min_length=1, max_length=256)
    messages: List[Message] = Field(min_length=1, max_length=8)
    max_tokens: Optional[int] = Field(default=None, ge=1, le=4096)

    @field_validator("messages")
    @classmethod
    def has_user_message(cls, messages: List[Message]) -> List[Message]:
        if not any(message.role == "user" for message in messages):
            raise ValueError("At least one user message is required.")
        return messages


def _authorized(api_key: str, authorization: Optional[str]) -> None:
    if not api_key:
        raise HTTPException(status_code=503, detail={"error_code": "SERVICE_AUTH_NOT_CONFIGURED"})
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token or not hmac.compare_digest(token, api_key):
        raise HTTPException(status_code=401, detail={"error_code": "SERVICE_AUTH_FAILED"})


def _extract_content(request: ChatCompletionRequest, max_image_bytes: int, max_prompt_chars: int) -> tuple[bytes, str]:
    image_bytes: bytes | None = None
    text_parts: List[str] = []
    for message in request.messages:
        parts = message.content if isinstance(message.content, list) else [ContentPart(type="text", text=message.content)]
        for part in parts:
            if part.type == "text" and part.text:
                text_parts.append(part.text)
            elif part.type == "image_url" and part.image_url:
                if image_bytes is not None:
                    raise HTTPException(status_code=422, detail={"error_code": "SINGLE_IMAGE_ONLY"})
                url = part.image_url.url
                if not url.startswith("data:image/") or ";base64," not in url:
                    raise HTTPException(status_code=422, detail={"error_code": "IMAGE_URL_NOT_ALLOWED"})
                encoded = url.split(";base64,", 1)[1]
                try:
                    image_bytes = base64.b64decode(encoded, validate=True)
                except (binascii.Error, ValueError) as exc:
                    raise HTTPException(status_code=422, detail={"error_code": "INVALID_IMAGE_ENCODING"}) from exc
                if len(image_bytes) > max_image_bytes:
                    raise HTTPException(status_code=413, detail={"error_code": "IMAGE_TOO_LARGE"})
                from PIL import Image

                try:
                    with Image.open(io.BytesIO(image_bytes), formats=["PNG", "JPEG"]) as image:
                        if image.width * image.height > 25_000_000:
                            raise HTTPException(status_code=413, detail={"error_code": "IMAGE_TOO_LARGE"})
                        image.verify()
                except (OSError, ValueError, Image.DecompressionBombError) as exc:
                    raise HTTPException(status_code=422, detail={"error_code": "INVALID_IMAGE"}) from exc
    if image_bytes is None:
        raise HTTPException(status_code=422, detail={"error_code": "IMAGE_REQUIRED"})
    prompt = "\n".join(text_parts).strip()
    if not prompt:
        raise HTTPException(status_code=422, detail={"error_code": "PROMPT_REQUIRED"})
    if len(prompt) > max_prompt_chars:
        raise HTTPException(status_code=413, detail={"error_code": "PROMPT_TOO_LARGE"})
    return image_bytes, prompt


def create_app(settings: InferenceServiceSettings | None = None, runtime: PatramRuntime | None = None) -> FastAPI:
    service_settings = settings or InferenceServiceSettings()
    service_runtime = runtime or PatramRuntime(service_settings)
    semaphore = asyncio.Semaphore(max(1, service_settings.max_concurrency))
    app = FastAPI(title="Patram Inference Service", version="1.0.0")

    @app.middleware("http")
    async def request_size_guard(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or f"req-{uuid.uuid4().hex[:16]}"
        request.state.request_id = request_id
        content_length = request.headers.get("content-length")
        try:
            too_large = content_length is not None and int(content_length) > service_settings.max_request_bytes
        except ValueError:
            too_large = True
        if too_large:
            response = JSONResponse(status_code=413, content={"error_code": "REQUEST_TOO_LARGE", "request_id": request_id})
        else:
            response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    @app.exception_handler(RuntimeErrorResponse)
    async def runtime_error_handler(request: Request, exc: RuntimeErrorResponse):
        return JSONResponse(
            status_code=exc.status_code,
            content={"error_code": exc.error_code, "message": str(exc), "request_id": getattr(request.state, "request_id", None)},
        )

    @app.get("/health")
    @app.get("/healthz")
    def healthz() -> Dict[str, Any]:
        return {"status": "ok", **service_runtime.status()}

    @app.get("/ready")
    @app.get("/readyz")
    def readyz() -> Dict[str, Any]:
        if not service_runtime.ensure_ready():
            raise HTTPException(status_code=503, detail=service_runtime.status())
        return service_runtime.status()

    @app.get("/v1/models")
    def models(authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
        _authorized(service_settings.service_api_key, authorization)
        return {"object": "list", "data": [{"id": service_settings.model_id, "object": "model", "owned_by": "bharatgen"}], "service": service_runtime.status()}

    @app.post("/v1/inference")
    @app.post("/v1/chat/completions")
    async def chat_completions(payload: ChatCompletionRequest, authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
        _authorized(service_settings.service_api_key, authorization)
        if payload.model != service_settings.model_id:
            raise HTTPException(status_code=404, detail={"error_code": "MODEL_NOT_FOUND"})
        image_bytes, prompt = _extract_content(payload, service_settings.max_image_bytes, service_settings.max_prompt_chars)
        if semaphore.locked():
            raise HTTPException(status_code=429, detail={"error_code": "INFERENCE_BUSY"})
        await semaphore.acquire()
        worker = asyncio.create_task(asyncio.to_thread(service_runtime.infer, image_bytes, prompt))

        def release_slot(completed):
            semaphore.release()
            if not completed.cancelled():
                completed.exception()

        worker.add_done_callback(release_slot)
        try:
            result = await asyncio.wait_for(asyncio.shield(worker), timeout=max(1, service_settings.inference_timeout_seconds))
        except asyncio.TimeoutError as exc:
            raise HTTPException(status_code=504, detail={"error_code": "INFERENCE_TIMEOUT"}) from exc
        return {
            "id": f"patram-{uuid.uuid4().hex[:16]}",
            "object": "chat.completion",
            "model": result["model_id"],
            "choices": [{"index": 0, "message": {"role": "assistant", "content": result["response"]}, "finish_reason": "stop"}],
            "patram": {"revision": result["revision"], "latency_ms": result["latency_ms"], "state": result["state"]},
        }

    return app


app = create_app()
