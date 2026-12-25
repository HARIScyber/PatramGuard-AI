"""Pydantic domain schemas shared across agents, API, and evaluation."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class DecisionStatus(str, Enum):
    ACCEPT = "ACCEPT"
    SEND_FOR_REVIEW = "SEND_FOR_REVIEW"
    ABSTAIN = "ABSTAIN"
    QUARANTINED = "QUARANTINED"


class ExecutionMode(str, Enum):
    REAL_PATRAM_TRANSFORMERS = "real_patram_transformers"
    REAL_PATRAM_VLLM = "real_patram_vllm"
    MOCK_TEST_ONLY = "mock_test_only"
    HEURISTIC_TEST_ONLY = "heuristic_test_only"


class SecurityStatus(str, Enum):
    CLEAN = "CLEAN"
    WARNING = "WARNING"
    BLOCKED = "BLOCKED"
    QUARANTINED = "QUARANTINED"


class DocumentStatus(str, Enum):
    UPLOADED = "UPLOADED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    QUARANTINED = "QUARANTINED"
    FAILED = "FAILED"


class FieldCriticality(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ExtractionTask(str, Enum):
    GENERAL = "general_extraction"
    INVOICE = "invoice_extraction"
    RECEIPT = "receipt_extraction"
    IDENTITY = "identity_extraction"
    FORM = "form_extraction"
    CERTIFICATE = "certificate_extraction"
    VQA = "document_vqa"


class BoundingBox(BaseModel):
    x1: float
    y1: float
    x2: float
    y2: float
    page_width: Optional[float] = None
    page_height: Optional[float] = None
    coordinate_system: str = "pixel"


class EvidenceItem(BaseModel):
    evidence_id: str
    page_number: int = 1
    source_text: str = ""
    bbox: Optional[BoundingBox] = None
    crop_path: Optional[str] = None
    source_type: str = "document_text"
    matched_ratio: float = 0.0


class RawExtractedField(BaseModel):
    field_name: str
    field_type: str = "text"
    value: Optional[str] = None
    raw_value: Optional[str] = None
    page_number: int = 1
    evidence_text: Optional[str] = None
    bbox: Optional[BoundingBox] = None
    model_reported_confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    model_abstained: bool = False
    criticality: FieldCriticality = FieldCriticality.MEDIUM


class VerificationOutcome(BaseModel):
    verification_status: str = "NEEDS_REVIEW"
    normalized_value: Optional[str] = None
    patram_value: Optional[str] = None
    model_confidence: Optional[float] = None
    ocr_line_confidence: Optional[float] = None
    disagreement: bool = False
    independent_value: Optional[str] = None
    independent_method: str = "pymupdf_text_layout"
    native_reader_value: Optional[str] = None
    native_reader_method: Optional[str] = None
    native_reader_agreement: Optional[float] = None
    verifier_model_id: str = "deterministic:pymupdf_regex_v1"
    verifier_model_revision: str = "local"
    ocr_engine: str = "pymupdf_native_text"
    ocr_engine_version: str = "n/a"
    ocr_text: str = ""
    ocr_value: Optional[str] = None
    ocr_agreement: Optional[float] = None
    ocr_available: bool = False
    ocr_shared_source: bool = False
    ocr_executed: bool = False
    ocr_execution_status: str = "NOT_REQUESTED"
    ocr_error: Optional[str] = None
    ocr_error_code: Optional[str] = None
    ocr_source: Optional[str] = None
    ocr_source_page: Optional[int] = None
    ocr_source_crop_path: Optional[str] = None
    ocr_unavailable_policy: str = "allow_native"
    evidence_source: str = "document_text_layer"
    shared_model: bool = False
    correlated_error_limitation: Optional[str] = None
    independent_agreement: float = 0.0
    crop_value: Optional[str] = None
    crop_agreement: Optional[float] = None
    crop_image_path: Optional[str] = None
    format_valid: bool = True
    format_errors: List[str] = Field(default_factory=list)
    cross_field_valid: bool = True
    cross_field_errors: List[str] = Field(default_factory=list)
    evidence_grounded: bool = False
    evidence_overlap: float = 0.0
    confusable_chars_detected: bool = False
    confusable_details: List[str] = Field(default_factory=list)
    contradiction_detected: bool = False
    contradiction_details: List[str] = Field(default_factory=list)
    unreadable_detected: bool = False
    notes: List[str] = Field(default_factory=list)


class RiskBreakdown(BaseModel):
    overall_risk: float = Field(ge=0.0, le=1.0)
    image_quality_risk: float = Field(default=0.0, ge=0.0, le=1.0)
    disagreement_risk: float = Field(default=0.0, ge=0.0, le=1.0)
    crop_risk: float = Field(default=0.0, ge=0.0, le=1.0)
    evidence_risk: float = Field(default=0.0, ge=0.0, le=1.0)
    validation_risk: float = Field(default=0.0, ge=0.0, le=1.0)
    security_risk: float = Field(default=0.0, ge=0.0, le=1.0)
    confusable_risk: float = Field(default=0.0, ge=0.0, le=1.0)
    criticality_multiplier: float = 1.0
    risk_factors: List[str] = Field(default_factory=list)


class VerifiedFieldResult(BaseModel):
    field_id: str
    field_name: str
    field_type: str = "text"
    value: Optional[str] = None
    page_number: int = 1
    criticality: FieldCriticality = FieldCriticality.MEDIUM
    decision: DecisionStatus
    decision_reasons: List[str] = Field(default_factory=list)
    decision_codes: List[str] = Field(default_factory=list)
    evidence: List[EvidenceItem] = Field(default_factory=list)
    verification: VerificationOutcome
    risk: RiskBreakdown
    pii_detected: bool = False
    pii_types: List[str] = Field(default_factory=list)
    masked_value: Optional[str] = None
    model_name: str = "unknown"
    execution_mode: ExecutionMode = ExecutionMode.HEURISTIC_TEST_ONLY
    is_mock_model: bool = True


class SecurityScanResult(BaseModel):
    status: SecurityStatus = SecurityStatus.CLEAN
    quarantined: bool = False
    file_validation_passed: bool = True
    file_validation_issues: List[str] = Field(default_factory=list)
    clamav_status: str = "unavailable"
    clamav_details: str = ""
    yara_status: str = "unavailable"
    yara_matches: List[Dict[str, Any]] = Field(default_factory=list)
    pdf_active_content_flags: List[str] = Field(default_factory=list)
    prompt_injection_detected: bool = False
    prompt_injection_findings: List[Dict[str, Any]] = Field(default_factory=list)
    alerts: List[str] = Field(default_factory=list)


class ReviewDecisionRequest(BaseModel):
    action: str = Field(..., pattern="^(accept|correct|reject)$")
    corrected_value: Optional[str] = None
    reviewer_name: str = Field(default="reviewer", min_length=1, max_length=120)
    notes: str = Field(default="", max_length=2000)


class CredentialIssueRequest(BaseModel):
    subject_id: str = Field(..., min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:@-]+$")
    role: str = Field(..., pattern="^(user|reviewer|administrator)$")
    expires_in_seconds: Optional[int] = Field(default=86_400, ge=60, le=31_536_000)
    label: Optional[str] = Field(default=None, max_length=160)
    display_name: Optional[str] = Field(default=None, max_length=160)


class UserStatusRequest(BaseModel):
    status: str = Field(..., pattern="^(active|disabled)$")


class ExtractRequest(BaseModel):
    task: ExtractionTask = ExtractionTask.GENERAL
    question: Optional[str] = None
    requested_fields: Optional[List[str]] = None


class PromptTestRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=10000)


class EvaluationRunRequest(BaseModel):
    dataset: str = "stress_bench"
    split: str = "test"
    use_dev_calibration: bool = True
    max_samples: Optional[int] = Field(default=None, ge=1, le=500)


class ModelHardwareReport(BaseModel):
    cuda_available: bool
    gpu_name: Optional[str] = None
    vram_total_gb: Optional[float] = None
    ram_total_gb: float
    ram_available_gb: float
    hf_token_configured: bool
    transformers_installed: bool
    torch_installed: bool
    estimated_model_size_gb: float = 14.45
    can_run_local_bf16: bool = False
    active_mode: str
    real_patram_inference: bool
    blocker_reasons: List[str] = Field(default_factory=list)
    last_checked: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
