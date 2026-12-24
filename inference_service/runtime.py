"""Lazy Patram runtime for the standalone service."""

from __future__ import annotations

import io
import threading
import time
from enum import StrEnum
from typing import Any, Dict

from inference_service.config import InferenceServiceSettings


class RuntimeState(StrEnum):
    STARTING = "STARTING"
    MODEL_LOADING = "MODEL_LOADING"
    READY = "READY"
    UNAVAILABLE = "UNAVAILABLE"
    FAILED = "FAILED"


class RuntimeErrorResponse(RuntimeError):
    def __init__(self, message: str, error_code: str, status_code: int = 503) -> None:
        super().__init__(message)
        self.error_code = error_code
        self.status_code = status_code


class PatramRuntime:
    def __init__(self, settings: InferenceServiceSettings) -> None:
        self.settings = settings
        self.state = RuntimeState.STARTING
        self._state_lock = threading.Lock()
        self._processor: Any = None
        self._model: Any = None
        self._last_error: str | None = None

    def status(self) -> Dict[str, Any]:
        return {
            "state": self.state.value,
            "model_id": self.settings.model_id,
            "revision": self.settings.model_revision,
            "mode": self.settings.mode,
            "error": self._last_error,
        }

    def ensure_ready(self) -> bool:
        if self.state == RuntimeState.READY:
            return True
        with self._state_lock:
            if self.state == RuntimeState.READY:
                return True
            if self.settings.mode != "local":
                self.state = RuntimeState.UNAVAILABLE
                self._last_error = "Inference service mode is disabled."
                return False
            self.state = RuntimeState.MODEL_LOADING
            try:
                from backend.config import Settings
                from backend.model.model_loader import inspect_patram_readiness

                backend_settings = Settings(
                    patram_mode="transformers",
                    patram_model_id=self.settings.model_id,
                    patram_model_revision=self.settings.model_revision,
                    patram_trust_remote_code=self.settings.trust_remote_code,
                    patram_max_new_tokens=self.settings.max_new_tokens,
                )
                readiness = inspect_patram_readiness(backend_settings)
                if not readiness.can_run_local_bf16:
                    self.state = RuntimeState.UNAVAILABLE
                    self._last_error = "; ".join(readiness.blocker_reasons)
                    return False
                import torch  # type: ignore
                from transformers import AutoModelForImageTextToText, AutoProcessor  # type: ignore

                token = backend_settings.effective_hf_token or None
                self._processor = AutoProcessor.from_pretrained(
                    self.settings.model_id,
                    revision=self.settings.model_revision,
                    trust_remote_code=self.settings.trust_remote_code,
                    token=token,
                )
                self._model = AutoModelForImageTextToText.from_pretrained(
                    self.settings.model_id,
                    revision=self.settings.model_revision,
                    trust_remote_code=self.settings.trust_remote_code,
                    torch_dtype=torch.bfloat16,
                    device_map="auto",
                    token=token,
                ).eval()
                self.state = RuntimeState.READY
                self._last_error = None
                return True
            except Exception as exc:
                self._processor = None
                self._model = None
                self.state = RuntimeState.FAILED
                self._last_error = type(exc).__name__
                return False

    def infer(self, image_bytes: bytes, prompt: str) -> Dict[str, Any]:
        if not self.ensure_ready():
            raise RuntimeErrorResponse(
                self._last_error or "Patram model is unavailable.",
                "MODEL_UNAVAILABLE" if self.state == RuntimeState.UNAVAILABLE else "MODEL_FAILED",
            )
        started = time.perf_counter()
        try:
            import torch  # type: ignore
            from PIL import Image

            with Image.open(io.BytesIO(image_bytes)) as source_image:
                image = source_image.convert("RGB")
            inputs = self._processor(text=prompt, images=image, return_tensors="pt").to(self._model.device)
            with torch.no_grad():
                output_ids = self._model.generate(
                    **inputs,
                    max_new_tokens=self.settings.max_new_tokens,
                    do_sample=False,
                )
            raw_response = self._processor.batch_decode(
                output_ids[:, inputs["input_ids"].shape[1] :], skip_special_tokens=True
            )[0]
            return {
                "response": raw_response,
                "model_id": self.settings.model_id,
                "revision": self.settings.model_revision,
                "latency_ms": round((time.perf_counter() - started) * 1000, 2),
                "state": RuntimeState.READY.value,
            }
        except Exception as exc:
            self.state = RuntimeState.FAILED
            self._last_error = type(exc).__name__
            raise RuntimeErrorResponse("Patram inference failed.", "MODEL_FAILED") from exc
