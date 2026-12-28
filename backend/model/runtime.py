"""Application-scoped Patram client and bounded, image-only verification."""

import re
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

from fastapi import Request
from PIL import Image, ImageDraw, ImageFont

from backend.config import Settings
from backend.model.patram_client import ModelAdapterError, PatramClient, VLLMEndpointAdapter
from backend.schemas.models import ExtractionTask

MODEL_ID = "bharatgenai/Patram1.5-7B"
VERIFICATION_SECONDS = 300


def get_patram_client(request: Request) -> PatramClient:
    return request.app.state.patram.client


class PatramRuntime:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._client = None
        self._initializing = Lock()
        self._checking = Lock()
        self._last_check = None

    @property
    def client(self) -> PatramClient:
        with self._initializing:
            if self._client is None:
                self._client = PatramClient(self.settings)
            return self._client

    def blocker(self):
        if self.settings.patram_model_id != MODEL_ID:
            return "Configure the official Patram 1.5–7B model ID."
        if self.client.adapter.is_mock:
            return "Rule-based extraction is enabled. Configure a GPU endpoint or local Transformers and restart."
        if isinstance(self.client.adapter, VLLMEndpointAdapter):
            if not self.settings.patram_endpoint_url.strip():
                return "Set PATRAM_ENDPOINT_URL on the backend and restart."
        elif not self.client.readiness.can_run_local_bf16:
            return "Local GPU or model access requirements are not met."
        elif not re.fullmatch("[0-9a-fA-F]{40}", self.settings.patram_model_revision):
            return "Pin PATRAM_MODEL_REVISION to a reviewed commit."
        return None

    def readiness(self):
        blocker = self.blocker()
        endpoint = None
        if not blocker and isinstance(self.client.adapter, VLLMEndpointAdapter):
            endpoint = self.client.adapter.check_endpoint_readiness()
        if blocker:
            verdict = "BLOCKED"
        elif endpoint and not endpoint["ready"]:
            verdict = "ENDPOINT_NOT_READY"
            blocker = endpoint["reason"]
        else:
            verdict = "READY"
        return {
            "execution_mode": self.client.adapter.execution_mode.value,
            "real_patram_inference": False,
            "verdict": verdict,
            "endpoint_readiness": endpoint,
            "blocker_reasons": [blocker] if blocker else [],
        }

    def status(self):
        blocker = self.blocker()
        if blocker:
            return {"state": "blocked", "message": blocker}
        if self._checking.locked():
            return {"state": "checking", "message": "Checking a synthetic invoice image."}
        check = self._last_check
        if not check:
            return {"state": "unverified", "message": "Configured. Run an image check to verify inference."}
        finished, checked_at, failure, failure_marker = check
        if not failure and self.client.failure_marker is not failure_marker:
            failure = "A later inference request failed. Verify the model again."
        if failure:
            return {"state": "failed", "message": failure, "checked_at": checked_at}
        remaining = VERIFICATION_SECONDS - (time.monotonic() - finished)
        if remaining <= 0:
            return {"state": "expired", "message": "Previous check expired. Verify again.", "checked_at": checked_at}
        return {"state": "active", "message": "Patram read the synthetic invoice number correctly.",
                "checked_at": checked_at, "valid_for_seconds": remaining}

    def verify(self):
        if self.blocker() or not self._checking.acquire(blocking=False):
            return self.status()
        try:
            failure_marker = self.client.failure_marker
            self._last_check = None
            try:
                failure = self._check_image()
            except ModelAdapterError as error:
                failure = f"Patram verification failed ({error.error_code}). Check model access and configuration."
            except (OSError, RuntimeError, ValueError, ImportError):
                failure = "The image check could not run. Check server dependencies and model access."
            self._last_check = (time.monotonic(), datetime.now(timezone.utc).isoformat(), failure, failure_marker)
        finally:
            self._checking.release()
        return self.status()

    def _check_image(self):
        readiness = self.readiness()
        if readiness["verdict"] != "READY":
            return readiness["blocker_reasons"][0]
        number = str(10_000_000 + secrets.randbelow(90_000_000))
        with TemporaryDirectory() as folder:
            path = Path(folder) / "invoice.png"
            image = Image.new("RGB", (900, 220), "white")
            ImageDraw.Draw(image).text((45, 72), f"Invoice number: {number}", fill="black",
                                       font=ImageFont.load_default(size=48))
            image.save(path)
            result = self.client.extract([path], [], task=ExtractionTask.INVOICE, requested_fields=["invoice_number"])
        if result.get("real_patram_inference") is not True or result.get("is_mock") is not False:
            return "No real inference result was received."
        if isinstance(self.client.adapter, VLLMEndpointAdapter) and result.get("reported_model") != MODEL_ID:
            return "The inference response did not confirm the requested model ID."
        fields = [field for field in result["fields"] if field.field_name == "invoice_number"]
        if len(fields) != 1 or fields[0].model_abstained or fields[0].value != number:
            return "The model did not return the expected invoice number."
        return None
