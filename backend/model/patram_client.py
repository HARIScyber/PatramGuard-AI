"""Reusable adapter for BharatGen Patram 1.5 - 7B with strict execution-mode separation.

Phase 3 resilience features:
- Separate connect and read/inference timeouts.
- Exponential backoff with jitter for transient HTTP 429/500/502/503 and transport errors.
- Immediate non-retry failure on 401/403 authentication errors and schema/config errors.
- Request correlation IDs (``X-Request-ID``) and structured error codes.
- Readiness probe (``check_endpoint_readiness``) separate from ``/health``.
- Zero silent fallback from real execution modes to mock/heuristic inference.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from backend.config import Settings, get_settings
from backend.model.inference import (
    InvalidModelResponseError,
    build_isolated_prompt,
    parse_patram_json_response_strict,
)
from backend.model.mock_model import MOCK_MODEL_NAME, extract_with_mock_heuristic
from backend.model.model_loader import inspect_patram_readiness
from backend.schemas.models import ExecutionMode, ExtractionTask, ModelHardwareReport, RawExtractedField

logger = logging.getLogger(__name__)

TRANSIENT_HTTP_STATUS = {429, 500, 502, 503, 504}
AUTH_HTTP_STATUS = {401, 403}


class ModelAdapterError(RuntimeError):
    """Raised when an explicitly requested real Patram 1.5 backend cannot execute."""

    def __init__(
        self,
        message: str,
        error_code: str = "MODEL_UNAVAILABLE",
        details: Optional[Dict[str, Any]] = None,
        retryable: bool = False,
        request_id: Optional[str] = None,
        http_status: Optional[int] = None,
        model_state: str = "MODEL_FAILED",
    ) -> None:
        super().__init__(message)
        self.error_code = error_code
        self.details = details or {}
        self.retryable = retryable
        self.request_id = request_id or uuid.uuid4().hex[:12]
        self.http_status = http_status
        self.model_state = model_state


class BasePatramAdapter(ABC):
    @property
    @abstractmethod
    def model_name(self) -> str: ...

    @property
    @abstractmethod
    def execution_mode(self) -> ExecutionMode: ...

    @property
    @abstractmethod
    def is_mock(self) -> bool: ...

    @abstractmethod
    def extract(
        self,
        image_paths: List[Path],
        page_texts: List[Dict[str, Any]],
        task: ExtractionTask = ExtractionTask.GENERAL,
        question: Optional[str] = None,
        requested_fields: Optional[List[str]] = None,
        quality_scores: Optional[Dict[int, float]] = None,
    ) -> Dict[str, Any]: ...


class MockTestOnlyAdapter(BasePatramAdapter):
    """Explicitly labelled heuristic/test-only fallback (NEVER real Patram 1.5)."""

    def __init__(self, mode: ExecutionMode = ExecutionMode.HEURISTIC_TEST_ONLY) -> None:
        self._mode = mode

    @property
    def model_name(self) -> str:
        return MOCK_MODEL_NAME if self._mode == ExecutionMode.HEURISTIC_TEST_ONLY else "mock_test_only:fixture_adapter"

    @property
    def execution_mode(self) -> ExecutionMode:
        return self._mode

    @property
    def is_mock(self) -> bool:
        return True

    @property
    def model_state(self) -> str:
        return "MODEL_UNAVAILABLE"

    def extract(
        self,
        image_paths: List[Path],
        page_texts: List[Dict[str, Any]],
        task: ExtractionTask = ExtractionTask.GENERAL,
        question: Optional[str] = None,
        requested_fields: Optional[List[str]] = None,
        quality_scores: Optional[Dict[int, float]] = None,
    ) -> Dict[str, Any]:
        req_id = uuid.uuid4().hex[:12]
        t0 = time.perf_counter()
        result = extract_with_mock_heuristic(
            page_texts=page_texts,
            task=task,
            question=question,
            requested_fields=requested_fields,
            quality_scores=quality_scores,
        )
        result["request_id"] = req_id
        result["model_name"] = self.model_name
        result["execution_mode"] = self.execution_mode.value
        result["is_mock"] = True
        result["real_patram_inference"] = False
        result["latency_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        return result


class VLLMEndpointAdapter(BasePatramAdapter):
    """Real Patram 1.5 - 7B inference via OpenAI-compatible vLLM server with jittered retries."""

    MAX_RETRIES = 2
    CONNECT_TIMEOUT_SECONDS = 10.0

    def __init__(self, settings: Settings, sleep_fn=time.sleep) -> None:
        self._settings = settings
        self._sleep = sleep_fn

    @property
    def model_name(self) -> str:
        return f"vllm:{self._settings.patram_model_id}"

    @property
    def execution_mode(self) -> ExecutionMode:
        return ExecutionMode.REAL_PATRAM_VLLM

    @property
    def is_mock(self) -> bool:
        return False

    @property
    def model_state(self) -> str:
        return "ENDPOINT_UNVERIFIED" if self._settings.patram_endpoint_url else "MODEL_UNAVAILABLE"

    def _timeout(self) -> httpx.Timeout:
        return httpx.Timeout(
            connect=min(self.CONNECT_TIMEOUT_SECONDS, float(self._settings.patram_timeout_seconds)),
            read=float(self._settings.patram_timeout_seconds),
            write=15.0,
            pool=5.0,
        )

    def check_endpoint_readiness(self) -> Dict[str, Any]:
        """Probe remote vLLM ``/v1/models`` readiness without running inference."""
        if not self._settings.patram_endpoint_url:
            return {"ready": False, "reason": "PATRAM_ENDPOINT_URL not configured"}
        url = self._settings.patram_endpoint_url.rstrip("/") + "/v1/models"
        headers = {}
        if self._settings.patram_api_key:
            headers["Authorization"] = f"Bearer {self._settings.patram_api_key}"
        try:
            with httpx.Client(timeout=self._timeout()) as client:
                r = client.get(url, headers=headers)
                if r.status_code in AUTH_HTTP_STATUS:
                    return {"ready": False, "reason": f"Auth rejected (HTTP {r.status_code})", "http_status": r.status_code}
                r.raise_for_status()
                body = r.json()
                service = body.get("service")
                if service is not None and service.get("state") != "READY":
                    return {"ready": False, "reason": "Inference service has not loaded the model.", "model_state": "MODEL_UNAVAILABLE"}
                models = [m.get("id") for m in body.get("data", [])]
                if self._settings.patram_model_id not in models:
                    return {
                        "ready": False,
                        "reason": "Configured model identifier is not advertised by the endpoint.",
                        "models": models,
                        "target_model": self._settings.patram_model_id,
                        "model_state": "MODEL_UNAVAILABLE",
                    }
                return {"ready": True, "models": models, "target_model": self._settings.patram_model_id, "model_state": "MODEL_READY"}
        except Exception as exc:
            return {"ready": False, "reason": f"Endpoint unreachable: {type(exc).__name__}", "model_state": "MODEL_UNAVAILABLE"}

    def extract(
        self,
        image_paths: List[Path],
        page_texts: List[Dict[str, Any]],
        task: ExtractionTask = ExtractionTask.GENERAL,
        question: Optional[str] = None,
        requested_fields: Optional[List[str]] = None,
        quality_scores: Optional[Dict[int, float]] = None,
    ) -> Dict[str, Any]:
        req_id = uuid.uuid4().hex[:12]
        if not self._settings.patram_endpoint_url:
            raise ModelAdapterError(
                "PATRAM_ENDPOINT_URL is not configured for real_patram_vllm mode.",
                error_code="ENDPOINT_MISSING",
                retryable=False,
                request_id=req_id,
                model_state="MODEL_UNAVAILABLE",
            )

        t0 = time.perf_counter()
        combined_text = "\n\n".join(
            f"[Page {p.get('page_number', 1)}]\n{p.get('text', '')}" for p in page_texts
        )
        prompts = build_isolated_prompt(task, combined_text, question, requested_fields)

        user_content: List[Dict[str, Any]] = []
        valid_images = 0
        for img_path in image_paths[:4]:
            if img_path.exists() and img_path.is_file() and img_path.stat().st_size > 0:
                b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
                mime = "image/png" if img_path.suffix.lower() == ".png" else "image/jpeg"
                user_content.append(
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}
                )
                valid_images += 1
        if image_paths and valid_images == 0:
            raise ModelAdapterError(
                "No valid non-empty document image found for Patram 1.5 multimodal inference.",
                error_code="INVALID_IMAGE_INPUT",
                retryable=False,
                request_id=req_id,
            )
        user_content.append({"type": "text", "text": prompts["user"]})

        headers = {"Content-Type": "application/json", "X-Request-ID": req_id}
        if self._settings.patram_api_key:
            headers["Authorization"] = f"Bearer {self._settings.patram_api_key}"

        url = self._settings.patram_endpoint_url.rstrip("/") + "/v1/chat/completions"
        payload = {
            "model": self._settings.patram_model_id,
            "messages": [
                {"role": "system", "content": prompts["system"]},
                {"role": "user", "content": user_content},
            ],
            "max_tokens": self._settings.patram_max_new_tokens,
            "temperature": 0.0,
        }

        body: Optional[Dict[str, Any]] = None
        for attempt in range(self.MAX_RETRIES + 1):
            try:
                with httpx.Client(timeout=self._timeout()) as client:
                    resp = client.post(url, json=payload, headers=headers)
                    if resp.status_code in AUTH_HTTP_STATUS:
                        raise ModelAdapterError(
                            f"vLLM endpoint rejected credentials (HTTP {resp.status_code}).",
                            error_code="AUTH_FAILED",
                            retryable=False,
                            request_id=req_id,
                            http_status=resp.status_code,
                            model_state="MODEL_UNAVAILABLE",
                        )
                    if resp.status_code in TRANSIENT_HTTP_STATUS:
                        code = "RATE_LIMITED" if resp.status_code == 429 else "TRANSIENT_SERVICE_ERROR"
                        if attempt < self.MAX_RETRIES:
                            backoff = (0.4 * (2**attempt)) + random.uniform(0.0, 0.25)
                            self._sleep(backoff)
                            continue
                        raise ModelAdapterError(
                            f"vLLM transient failure HTTP {resp.status_code} after {self.MAX_RETRIES + 1} attempts (capacity/infrastructure issue, not silent fallback).",
                            error_code=code,
                            retryable=True,
                            request_id=req_id,
                            http_status=resp.status_code,
                            model_state="MODEL_FAILED",
                        )
                    resp.raise_for_status()
                    body = resp.json()
                    break
            except ModelAdapterError:
                raise
            except httpx.TimeoutException as exc:
                if attempt < self.MAX_RETRIES:
                    backoff = (0.4 * (2**attempt)) + random.uniform(0.0, 0.25)
                    self._sleep(backoff)
                    continue
                raise ModelAdapterError(
                    f"vLLM endpoint timed out after {self.MAX_RETRIES + 1} attempts: {exc}",
                    error_code="INFERENCE_TIMEOUT",
                    retryable=True,
                    request_id=req_id,
                    model_state="INFERENCE_TIMEOUT",
                ) from exc
            except httpx.TransportError as exc:
                if attempt < self.MAX_RETRIES:
                    backoff = (0.4 * (2**attempt)) + random.uniform(0.0, 0.25)
                    self._sleep(backoff)
                    continue
                raise ModelAdapterError(
                    f"vLLM endpoint unreachable after {self.MAX_RETRIES + 1} attempts: {exc}",
                    error_code="ENDPOINT_UNREACHABLE",
                    retryable=True,
                    request_id=req_id,
                    model_state="MODEL_UNAVAILABLE",
                ) from exc
            except (httpx.HTTPStatusError, ValueError) as exc:
                raise ModelAdapterError(
                    f"Non-retryable vLLM error: {exc}",
                    error_code="INVALID_MODEL_RESPONSE",
                    retryable=False,
                    request_id=req_id,
                    model_state="INVALID_MODEL_RESPONSE",
                ) from exc

        try:
            raw_text = body["choices"][0]["message"]["content"]  # type: ignore[index]
            if body.get("model") != self._settings.patram_model_id:
                raise ValueError("Missing or mismatched model identity")
            revision = body.get("patram", {}).get("revision")
            if revision and self._settings.patram_model_revision != "main" and revision != self._settings.patram_model_revision:
                raise ValueError("Unexpected model revision")
            if not isinstance(raw_text, str):
                raise ValueError("choices[0].message.content is not a string")
        except Exception as exc:
            raise ModelAdapterError(
                f"Unexpected vLLM response schema: {exc}",
                error_code="INVALID_MODEL_RESPONSE",
                retryable=False,
                request_id=req_id,
            ) from exc

        try:
            fields = parse_patram_json_response_strict(raw_text)
        except InvalidModelResponseError as exc:
            raise ModelAdapterError(
                f"Invalid Patram response: {exc}",
                error_code="INVALID_MODEL_RESPONSE",
                retryable=False,
                request_id=req_id,
                model_state="INVALID_MODEL_RESPONSE",
            ) from exc
        return {
            "request_id": req_id,
            "model_name": self.model_name,
            "model_revision": revision,
            "execution_mode": self.execution_mode.value,
            "is_mock": False,
            "real_patram_inference": True,
            "task": task.value,
            "fields": fields,
            "raw_response": raw_text,
            "abstention_detected": any(f.model_abstained for f in fields),
            "model_state": "MODEL_READY",
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
        }


class TransformersPatramAdapter(BasePatramAdapter):
    """Real local Hugging Face Transformers adapter for bharatgenai/Patram1.5-7B."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._processor = None
        self._model = None
        self._model_state = "MODEL_UNAVAILABLE"

    @property
    def model_name(self) -> str:
        return f"transformers:{self._settings.patram_model_id}"

    @property
    def execution_mode(self) -> ExecutionMode:
        return ExecutionMode.REAL_PATRAM_TRANSFORMERS

    @property
    def is_mock(self) -> bool:
        return False

    @property
    def model_state(self) -> str:
        return self._model_state

    def _lazy_load(self, req_id: str) -> None:
        if self._model is not None and self._processor is not None:
            self._model_state = "MODEL_READY"
            return
        self._model_state = "MODEL_LOADING"
        readiness = inspect_patram_readiness(self._settings)
        if not readiness.can_run_local_bf16:
            self._model_state = "MODEL_UNAVAILABLE"
            raise ModelAdapterError(
                "Local Patram 1.5 - 7B cannot load (no silent fallback): " + "; ".join(readiness.blocker_reasons),
                error_code="HARDWARE_OR_AUTH_BLOCKED",
                details={"blockers": readiness.blocker_reasons},
                retryable=False,
                request_id=req_id,
                model_state="MODEL_UNAVAILABLE",
            )
        import torch  # type: ignore
        from transformers import AutoModelForImageTextToText, AutoProcessor  # type: ignore

        token = self._settings.effective_hf_token or None
        try:
            self._processor = AutoProcessor.from_pretrained(
                self._settings.patram_model_id,
                revision=self._settings.patram_model_revision,
                trust_remote_code=self._settings.patram_trust_remote_code,
                token=token,
            )
            self._model = AutoModelForImageTextToText.from_pretrained(
                self._settings.patram_model_id,
                revision=self._settings.patram_model_revision,
                trust_remote_code=self._settings.patram_trust_remote_code,
                torch_dtype=torch.bfloat16 if torch.cuda.is_available() else torch.float32,
                device_map="auto",
                token=token,
            )
        except Exception as exc:
            self._model_state = "MODEL_FAILED"
            raise ModelAdapterError(
                f"Failed to load {self._settings.patram_model_id}@{self._settings.patram_model_revision}: {exc}",
                error_code="MODEL_LOAD_FAILED",
                retryable=False,
                request_id=req_id,
                model_state="MODEL_FAILED",
            ) from exc
        self._model_state = "MODEL_READY"

    def _extract_in_process(
        self,
        image_paths: List[Path],
        page_texts: List[Dict[str, Any]],
        task: ExtractionTask,
        question: Optional[str],
        requested_fields: Optional[List[str]],
    ) -> Dict[str, Any]:
        """Execute inside the dedicated worker only; never called by the API path."""
        from PIL import Image

        req_id = uuid.uuid4().hex[:12]
        self._lazy_load(req_id)
        assert self._processor is not None and self._model is not None
        import torch  # type: ignore

        started = time.perf_counter()
        combined_text = "\n\n".join(p.get("text", "") for p in page_texts)
        prompts = build_isolated_prompt(task, combined_text, question, requested_fields)
        image = Image.open(image_paths[0]).convert("RGB")
        prompt_text = f"{prompts['system']}\n\n{prompts['user']}"
        try:
            inputs = self._processor(text=prompt_text, images=image, return_tensors="pt").to(self._model.device)
            with torch.no_grad():
                output_ids = self._model.generate(
                    **inputs,
                    max_new_tokens=self._settings.patram_max_new_tokens,
                    do_sample=False,
                )
            raw_text = self._processor.batch_decode(
                output_ids[:, inputs["input_ids"].shape[1] :], skip_special_tokens=True
            )[0]
        finally:
            image.close()
        try:
            fields = parse_patram_json_response_strict(raw_text)
        except InvalidModelResponseError as exc:
            raise ModelAdapterError(
                f"Invalid Patram response: {exc}",
                error_code="INVALID_MODEL_RESPONSE",
                retryable=False,
                request_id=req_id,
                model_state="INVALID_MODEL_RESPONSE",
            ) from exc
        return {
            "request_id": req_id,
            "model_name": self.model_name,
            "model_revision": self._settings.patram_model_revision,
            "execution_mode": self.execution_mode.value,
            "is_mock": False,
            "real_patram_inference": True,
            "task": task.value,
            "fields": fields,
            "raw_response": raw_text,
            "abstention_detected": any(f.model_abstained for f in fields),
            "model_state": "MODEL_READY",
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        }

    def _run_local_worker(
        self,
        image_paths: List[Path],
        page_texts: List[Dict[str, Any]],
        task: ExtractionTask,
        question: Optional[str],
        requested_fields: Optional[List[str]],
        quality_scores: Optional[Dict[int, float]],
    ) -> Dict[str, Any]:
        req_id = uuid.uuid4().hex[:12]
        readiness = inspect_patram_readiness(self._settings)
        if not readiness.can_run_local_bf16:
            self._lazy_load(req_id)
        request_payload = {
            "image_paths": [str(path) for path in image_paths],
            "page_texts": page_texts,
            "task": task.value,
            "question": question,
            "requested_fields": requested_fields,
            "quality_scores": quality_scores,
            "model_id": self._settings.patram_model_id,
            "model_revision": self._settings.patram_model_revision,
            "trust_remote_code": self._settings.patram_trust_remote_code,
            "max_new_tokens": self._settings.patram_max_new_tokens,
        }
        self._model_state = "MODEL_LOADING"
        with tempfile.TemporaryDirectory(prefix="patram-local-worker-") as temp_dir:
            request_path = Path(temp_dir) / "request.json"
            request_path.write_text(json.dumps(request_payload), encoding="utf-8")
            environment = os.environ.copy()
            environment["PATRAM_LOCAL_WORKER"] = "1"
            command = [sys.executable, "-m", "backend.model.patram_worker", "--request", str(request_path)]
            try:
                completed = subprocess.run(
                    command,
                    cwd=str(Path(__file__).resolve().parents[2]),
                    env=environment,
                    capture_output=True,
                    text=True,
                    timeout=max(1, self._settings.patram_local_timeout_seconds),
                    check=False,
                )
            except subprocess.TimeoutExpired as exc:
                self._model_state = "MODEL_FAILED"
                raise ModelAdapterError(
                    "Local Patram worker exceeded the hard execution timeout.",
                    error_code="INFERENCE_TIMEOUT",
                    retryable=True,
                    request_id=req_id,
                    model_state="INFERENCE_TIMEOUT",
                ) from exc
        if completed.returncode != 0:
            self._model_state = "MODEL_FAILED"
            try:
                worker_result = json.loads(completed.stdout)
            except (json.JSONDecodeError, TypeError):
                worker_result = {}
            error_code = str(worker_result.get("error_code", "MODEL_WORKER_CRASH"))
            state = str(worker_result.get("model_state", "MODEL_FAILED"))
            raise ModelAdapterError(
                f"Local Patram worker failed with {error_code}.",
                error_code=error_code,
                details=worker_result.get("details", {}),
                retryable=False,
                request_id=req_id,
                model_state=state,
            )
        try:
            worker_result = json.loads(completed.stdout)
            fields = [RawExtractedField.model_validate(item) for item in worker_result["fields"]]
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            self._model_state = "MODEL_FAILED"
            raise ModelAdapterError(
                "Local Patram worker returned invalid structured output.",
                error_code="INVALID_MODEL_RESPONSE",
                retryable=False,
                request_id=req_id,
                model_state="INVALID_MODEL_RESPONSE",
            ) from exc
        self._model_state = "MODEL_READY"
        worker_result["fields"] = fields
        worker_result["request_id"] = req_id
        return worker_result

    def extract(
        self,
        image_paths: List[Path],
        page_texts: List[Dict[str, Any]],
        task: ExtractionTask = ExtractionTask.GENERAL,
        question: Optional[str] = None,
        requested_fields: Optional[List[str]] = None,
        quality_scores: Optional[Dict[int, float]] = None,
    ) -> Dict[str, Any]:
        if os.environ.get("PATRAM_LOCAL_WORKER") == "1":
            return self._extract_in_process(image_paths, page_texts, task, question, requested_fields)
        return self._run_local_worker(image_paths, page_texts, task, question, requested_fields, quality_scores)


class PatramClient:
    """Facade enforcing explicit execution-mode separation with zero silent fallback."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self.readiness: ModelHardwareReport = inspect_patram_readiness(self.settings)
        self.adapter: BasePatramAdapter = self._build_adapter(self.readiness)
        self._last_inference_verified = False

    def _build_adapter(self, readiness: ModelHardwareReport) -> BasePatramAdapter:
        mode = readiness.active_mode
        if mode == ExecutionMode.REAL_PATRAM_VLLM.value:
            return VLLMEndpointAdapter(self.settings)
        if mode == ExecutionMode.REAL_PATRAM_TRANSFORMERS.value:
            return TransformersPatramAdapter(self.settings)
        if mode == ExecutionMode.MOCK_TEST_ONLY.value:
            return MockTestOnlyAdapter(mode=ExecutionMode.MOCK_TEST_ONLY)
        return MockTestOnlyAdapter(mode=ExecutionMode.HEURISTIC_TEST_ONLY)

    def get_status(self) -> Dict[str, Any]:
        self.readiness = inspect_patram_readiness(self.settings)
        return {
            "model_id": self.settings.patram_model_id,
            "model_revision": self.settings.patram_model_revision,
            "active_adapter": self.adapter.model_name,
            "execution_mode": self.adapter.execution_mode.value,
            "active_mode": self.readiness.active_mode,
            "is_mock": self.adapter.is_mock,
            "inference_configured": self.readiness.inference_configured,
            "real_patram_inference": self._last_inference_verified,
            "model_state": (
                "MODEL_UNAVAILABLE"
                if self.adapter.is_mock or not self.readiness.inference_configured
                else getattr(self.adapter, "model_state", "MODEL_UNAVAILABLE")
            ),
            "hardware": self.readiness.model_dump(),
        }

    def extract(
        self,
        image_paths: List[Path],
        page_texts: List[Dict[str, Any]],
        task: ExtractionTask = ExtractionTask.GENERAL,
        question: Optional[str] = None,
        requested_fields: Optional[List[str]] = None,
        quality_scores: Optional[Dict[int, float]] = None,
    ) -> Dict[str, Any]:
        self._last_inference_verified = False
        result = self.adapter.extract(
            image_paths=image_paths,
            page_texts=page_texts,
            task=task,
            question=question,
            requested_fields=requested_fields,
            quality_scores=quality_scores,
        )
        self._last_inference_verified = not self.adapter.is_mock and result.get("real_patram_inference") is True
        return result
