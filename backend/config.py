"""Environment-driven configuration for PatramGuard AI."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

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

    database_url: str = f"sqlite:///{(PROJECT_ROOT / 'patramguard.db').as_posix()}"
    storage_root: str = str(PROJECT_ROOT / "storage")
    max_upload_size_mb: int = 25
    allowed_extensions: str = ".pdf,.jpg,.jpeg,.png"
    document_retention_hours: int = 168

    api_key: str = ""
    reviewer_api_key: str = ""
    quarantine_on_high_risk: bool = True
    enable_clamav: bool = True
    clamav_command: str = "clamscan"
    enable_yara: bool = True
    yara_rules_dir: str = str(PROJECT_ROOT / "security_rules")
    enable_prompt_protection: bool = True
    mask_pii_in_logs: bool = True

    # Patram 1.5 - 7B model configuration
    patram_mode: str = "auto"  # auto | transformers | vllm_endpoint | mock_test_only
    patram_model_id: str = "bharatgenai/Patram1.5-7B"
    patram_model_revision: str = "main"
    patram_endpoint_url: str = ""
    patram_api_key: str = ""
    patram_timeout_seconds: int = 60
    patram_max_new_tokens: int = 1024
    patram_trust_remote_code: bool = True
    hf_token: str = ""

    # Decision & Risk Thresholds (configurable; calibrated on dev split)
    accept_risk_threshold: float = 0.28
    review_risk_threshold: float = 0.62
    min_image_quality_score: float = 0.35
    min_independent_agreement: float = 0.80
    min_crop_agreement: float = 0.75
    min_evidence_overlap: float = 0.60

    # Independent OCR engine preference: auto | paddleocr | rapidocr_onnxruntime | tesseract | none
    ocr_engine: str = "auto"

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


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_storage_dirs()
    return settings
