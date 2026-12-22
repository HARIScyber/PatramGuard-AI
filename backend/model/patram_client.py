"""Reusable adapter for BharatGen Patram 1.5 - 7B with strict execution-mode separation.

Rules enforced:
- Real execution modes (``real_patram_transformers``, ``real_patram_vllm``) NEVER silently
  fall back to mock/heuristic inference on failure or missing GPU/auth.
- Every response includes explicit ``execution_mode``, ``is_mock``, ``real_patram_inference``,
  ``model_revision``, and ``latency_ms``.
"""

from __future__ import annotations

import base64
import logging
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from backend.config import Settings, get_settings
from backend.model.inference import build_isolated_prompt, parse_patram_json_response
from backend.model.mock_model import MOCK_MODEL_NAME, extract_with_mock_heuristic
from backend.model.model_loader import inspect_patram_readiness
from backend.schemas.models import ExecutionMode, ExtractionTask, ModelHardwareReport

logger = logging.getLogger(__name__)


class ModelAdapterError(RuntimeError):
    """Raised when an explicitly requested real Patram 1.5 backend cannot execute."""

    def __init__(self, message: str, error_code: str = "MODEL_UNAVAILABLE", details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(message)
        self.error_code = error_code
        self.details = details or {}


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

    def extract(
        self,
        image_paths: List[Path],
        page_texts: List[Dict[str, Any]],
        task: ExtractionTask = ExtractionTask.GENERAL,
        question: Optional[str] = None,
        requested_fields: Optional[List[str]] = None,
        quality_scores: Optional[Dict[int, float]] = None,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        result = extract_with_mock_heuristic(
            page_texts=page_texts,
            task=task,
            question=question,
            requested_fields=requested_fields,
            quality_scores=quality_scores,
        )
        result["model_name"] = self.model_name
        result["execution_mode"] = self.execution_mode.value
        result["is_mock"] = True
        result["real_patram_inference"] = False
        result["latency_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        return result


class VLLMEndpointAdapter(BasePatramAdapter):
    """Real Patram 1.5 - 7B inference via OpenAI-compatible vLLM server with controlled retries."""

    MAX_RETRIES = 2

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def model_name(self) -> str:
        return f"vllm:{self._settings.patram_model_id}"

    @property
    def execution_mode(self) -> ExecutionMode:
        return ExecutionMode.REAL_PATRAM_VLLM

    @property
    def is_mock(self) -> bool:
        return False

    def extract(
        self,
        image_paths: List[Path],
        page_texts: List[Dict[str, Any]],
        task: ExtractionTask = ExtractionTask.GENERAL,
        question: Optional[str] = None,
        requested_fields: Optional[List[str]] = None,
        quality_scores: Optional[Dict[int, float]] = None,
    ) -> Dict[str, Any]:
        if not self._settings.patram_endpoint_url:
            raise ModelAdapterError(
                "PATRAM_ENDPOINT_URL is not configured for real_patram_vllm mode.",
                error_code="ENDPOINT_MISSING",
            )

        t0 = time.perf_counter()
        combined_text = "\n\n".join(
            f"[Page {p.get('page_number', 1)}]\n{p.get('text', '')}" for p in page_texts
        )
        prompts = build_isolated_prompt(task, combined_text, question, requested_fields)

        user_content: List[Dict[str, Any]] = []
        for img_path in image_paths[:4]:
            if img_path.exists():
                b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
                mime = "image/png" if img_path.suffix.lower() == ".png" else "image/jpeg"
                user_content.append(
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}
                )
        user_content.append({"type": "text", "text": prompts["user"]})

        headers = {"Content-Type": "application/json"}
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

        last_err: Optional[Exception] = None
        body: Optional[Dict[str, Any]] = None
        for attempt in range(self.MAX_RETRIES + 1):
            try:
                with httpx.Client(timeout=self._settings.patram_timeout_seconds) as client:
                    resp = client.post(url, json=payload, headers=headers)
                    if resp.status_code in (401, 403):
                        raise ModelAdapterError(
                            f"vLLM endpoint rejected credentials (HTTP {resp.status_code}).",
                            error_code="AUTH_FAILED",
                        )
                    resp.raise_for_status()
                    body = resp.json()
                    break
            except ModelAdapterError:
                raise
            except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError) as exc:
                last_err = exc
                if attempt < self.MAX_RETRIES:
                    time.sleep(0.5 * (2**attempt))
                    continue
                raise ModelAdapterError(
                    f"vLLM Patram endpoint call failed after {self.MAX_RETRIES + 1} attempts: {exc}",
                    error_code="ENDPOINT_UNREACHABLE",
                ) from exc

        if not body or "choices" not in body or not body["choices"]:
            raise ModelAdapterError(
                f"Unexpected vLLM response schema (last_err={last_err}).",
                error_code="INVALID_MODEL_RESPONSE",
            )

        raw_text = body["choices"][0]["message"]["content"]
        fields = parse_patram_json_response(raw_text)
        return {
            "model_name": self.model_name,
            "model_revision": self._settings.patram_model_revision,
            "execution_mode": self.execution_mode.value,
            "is_mock": False,
            "real_patram_inference": True,
            "task": task.value,
            "fields": fields,
            "raw_response": raw_text,
            "abstention_detected": any(f.model_abstained for f in fields),
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
        }


class TransformersPatramAdapter(BasePatramAdapter):
    """Real local Hugging Face Transformers adapter for bharatgenai/Patram1.5-7B."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._processor = None
        self._model = None

    @property
    def model_name(self) -> str:
        return f"transformers:{self._settings.patram_model_id}"

    @property
    def execution_mode(self) -> ExecutionMode:
        return ExecutionMode.REAL_PATRAM_TRANSFORMERS

    @property
    def is_mock(self) -> bool:
        return False

    def _lazy_load(self) -> None:
        if self._model is not None and self._processor is not None:
            return
        readiness = inspect_patram_readiness(self._settings)
        if not readiness.can_run_local_bf16:
            raise ModelAdapterError(
                "Local Patram 1.5 - 7B cannot load (no silent fallback): " + "; ".join(readiness.blocker_reasons),
                error_code="HARDWARE_OR_AUTH_BLOCKED",
                details={"blockers": readiness.blocker_reasons},
            )
        import torch  # type: ignore
        from transformers import AutoModelForCausalLM, AutoProcessor  # type: ignore

        token = self._settings.effective_hf_token or None
        try:
            self._processor = AutoProcessor.from_pretrained(
                self._settings.patram_model_id,
                revision=self._settings.patram_model_revision,
                trust_remote_code=self._settings.patram_trust_remote_code,
                token=token,
            )
            self._model = AutoModelForCausalLM.from_pretrained(
                self._settings.patram_model_id,
                revision=self._settings.patram_model_revision,
                trust_remote_code=self._settings.patram_trust_remote_code,
                torch_dtype=torch.bfloat16 if torch.cuda.is_available() else torch.float32,
                device_map="auto",
                token=token,
            )
        except Exception as exc:
            raise ModelAdapterError(
                f"Failed to load {self._settings.patram_model_id}@{self._settings.patram_model_revision}: {exc}",
                error_code="MODEL_LOAD_FAILED",
            ) from exc

    def extract(
        self,
        image_paths: List[Path],
        page_texts: List[Dict[str, Any]],
        task: ExtractionTask = ExtractionTask.GENERAL,
        question: Optional[str] = None,
        requested_fields: Optional[List[str]] = None,
        quality_scores: Optional[Dict[int, float]] = None,
    ) -> Dict[str, Any]:
        from PIL import Image

        self._lazy_load()
        assert self._processor is not None and self._model is not None
        import torch  # type: ignore

        t0 = time.perf_counter()
        combined_text = "\n\n".join(p.get("text", "") for p in page_texts)
        prompts = build_isolated_prompt(task, combined_text, question, requested_fields)
        image = Image.open(image_paths[0]).convert("RGB")
        prompt_text = f"{prompts['system']}\n\n{prompts['user']}"

        inputs = self._processor(text=prompt_text, images=image, return_tensors="pt").to(
            self._model.device
        )
        with torch.no_grad():
            output_ids = self._model.generate(
                **inputs,
                max_new_tokens=self._settings.patram_max_new_tokens,
                do_sample=False,
            )
        raw_text = self._processor.batch_decode(
            output_ids[:, inputs["input_ids"].shape[1] :], skip_special_tokens=True
        )[0]
        fields = parse_patram_json_response(raw_text)
        return {
            "model_name": self.model_name,
            "model_revision": self._settings.patram_model_revision,
            "execution_mode": self.execution_mode.value,
            "is_mock": False,
            "real_patram_inference": True,
            "task": task.value,
            "fields": fields,
            "raw_response": raw_text,
            "abstention_detected": any(f.model_abstained for f in fields),
            "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
        }


class PatramClient:
    """Facade enforcing explicit execution-mode separation with zero silent fallback."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self.readiness: ModelHardwareReport = inspect_patram_readiness(self.settings)
        self.adapter: BasePatramAdapter = self._build_adapter(self.readiness)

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
            "real_patram_inference": (not self.adapter.is_mock) and self.readiness.real_patram_inference,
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
        return self.adapter.extract(
            image_paths=image_paths,
            page_texts=page_texts,
            task=task,
            question=question,
            requested_fields=requested_fields,
            quality_scores=quality_scores,
        )
