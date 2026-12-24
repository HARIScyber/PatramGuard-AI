"""Configuration for the isolated Patram inference service."""

from __future__ import annotations

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class InferenceServiceSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PATRAM_SERVICE_", extra="ignore")

    mode: str = "disabled"  # disabled | local
    service_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("service_api_key", "PATRAM_SERVICE_API_KEY", "PATRAM_SERVICE_SERVICE_API_KEY"),
        repr=False,
    )
    model_id: str = "bharatgenai/Patram1.5-7B"
    model_revision: str = "main"
    trust_remote_code: bool = True
    max_request_bytes: int = 12 * 1024 * 1024
    max_image_bytes: int = 8 * 1024 * 1024
    max_prompt_chars: int = 12_000
    max_concurrency: int = 1
    inference_timeout_seconds: int = 120
    max_new_tokens: int = 1024
