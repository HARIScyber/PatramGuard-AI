"""Environment-driven configuration for PatramGuard AI."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "PatramGuard AI"
    app_env: str = "development"
    app_debug: bool = False
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    database_url: str = Field(default=f"sqlite:///{(PROJECT_ROOT / 'patramguard.db').as_posix()}", repr=False, exclude=True)
    storage_root: str = str(PROJECT_ROOT / "storage")
    benchmark_results_dir: str = str(PROJECT_ROOT / "results")
    max_upload_size_mb: int = 25
    allowed_extensions: str = ".pdf,.jpg,.jpeg,.png"
    document_retention_hours: int = 168

    api_key: str = Field(default="", repr=False, exclude=True)
    reviewer_api_key: str = Field(default="", repr=False, exclude=True)
    admin_api_key: str = Field(default="", repr=False, exclude=True)
    auth_bootstrap_admin_key: str = Field(default="", repr=False, exclude=True)
    workspace_password: str = Field(default="", repr=False, exclude=True)
    workspace_session_seconds: int = Field(default=3600, ge=300, le=28800)
    redis_url: str = Field(default="", repr=False, exclude=True)
    redis_timeout_seconds: float = 1.0
    require_distributed_controls: bool = False
    api_user_id: str = "api-user"
    reviewer_user_id: str = "reviewer"
    admin_user_id: str = "administrator"
    auth_required_in_production: bool = True
    quarantine_on_high_risk: bool = True
    enable_clamav: bool = True
    require_clamav: bool = False
    clamav_command: str = "clamscan"
    enable_yara: bool = True
    yara_rules_dir: str = str(PROJECT_ROOT / "security_rules")
    enable_prompt_protection: bool = True
    mask_pii_in_logs: bool = True

    # Bounded document-processing resources
    max_pdf_pages: int = 20
    max_image_width: int = 10000
    max_image_height: int = 10000
    max_decoded_pixels: int = 50_000_000
    max_processing_seconds: int = 300
    max_concurrent_document_jobs: int = 2
    max_queue_length: int = 32
    max_concurrent_jobs_per_user: int = 1
    max_queue_jobs_per_user: int = 4
    rate_limit_window_seconds: int = 60
    upload_rate_limit_per_minute: int = 30
    processing_rate_limit_per_minute: int = 10
    auth_failure_limit_per_minute: int = 20

    # Patram 1.5 - 7B model configuration
    patram_mode: str = "auto"  # auto | transformers | vllm_endpoint | mock_test_only
    patram_model_id: str = "bharatgenai/Patram1.5-7B"
    patram_model_revision: str = "02bef1fe7f87ee19288aacca852a7314567e3d96"
    patram_endpoint_url: str = Field(default="", repr=False, exclude=True)
    patram_api_key: str = Field(default="", repr=False, exclude=True)
    patram_timeout_seconds: int = 60
    patram_max_new_tokens: int = 1024
    patram_trust_remote_code: bool = True
    hf_token: str = Field(default="", repr=False, exclude=True)

    # Decision & Risk Thresholds (configurable; calibrated on dev split)
    accept_risk_threshold: float = 0.28
    review_risk_threshold: float = 0.62
    min_image_quality_score: float = 0.35
    min_independent_agreement: float = 0.80
    min_crop_agreement: float = 0.75
    min_evidence_overlap: float = 0.60

    # Independent OCR engine preference: auto | paddleocr | rapidocr_onnxruntime | tesseract | none
    ocr_engine: str = "auto"
    ocr_timeout_seconds: int = 30
    ocr_tesseract_command: str = "tesseract"
    ocr_unavailable_policy: str = "review"  # review | abstain | allow_native

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def allowed_extension_list(self) -> List[str]:
        return [e.strip().lower() for e in self.allowed_extensions.split(",") if e.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def storage_path(self) -> Path:
        return Path(self.storage_root).resolve()

    @property
    def effective_hf_token(self) -> str:
        return (
            self.hf_token
            or os.environ.get("HF_TOKEN", "")
            or os.environ.get("HUGGING_FACE_HUB_TOKEN", "")
        )

    def ensure_storage_dirs(self) -> None:
        for sub in ("uploads", "pages", "crops", "quarantine", "preprocessed"):
            (self.storage_path / sub).mkdir(parents=True, exist_ok=True)

    def validate_runtime_security(self) -> None:
        """Fail startup rather than silently running an unsecured production API."""
        if self.require_clamav and not self.enable_clamav:
            raise RuntimeError("REQUIRE_CLAMAV requires ENABLE_CLAMAV.")
        if self.require_distributed_controls and not self.redis_url.strip():
            raise RuntimeError("REDIS_URL is required when distributed controls are mandatory.")
        if self.app_env.lower() != "production" or not self.auth_required_in_production:
            return
        if not self.auth_bootstrap_admin_key and not self.admin_api_key:
            raise RuntimeError(
                "Production authentication is misconfigured; set AUTH_BOOTSTRAP_ADMIN_KEY "
                "or the legacy ADMIN_API_KEY before starting the service."
            )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_storage_dirs()
    return settings
