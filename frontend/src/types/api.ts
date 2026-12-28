export type DecisionStatus = "ACCEPT" | "SEND_FOR_REVIEW" | "ABSTAIN" | "QUARANTINED";
export type SecurityStatus = "CLEAN" | "WARNING" | "BLOCKED" | "QUARANTINED";

export interface PatramVerification {
  state: "blocked" | "checking" | "unverified" | "active" | "failed" | "expired";
  message: string;
  checked_at?: string;
  valid_for_seconds?: number;
}

export interface SystemStatus {
  workspace_login?: boolean;
  ocr?: { available: boolean; engine: string; version: string };
  service: string;
  version: string;
  model: {
    model_id: string;
    model_revision?: string;
    active_adapter: string;
    execution_mode?: string;
    active_mode: string;
    is_mock: boolean;
    real_patram_inference: boolean;
    verification?: PatramVerification;
    hardware: {
      cuda_available: boolean;
      gpu_name: string | null;
      vram_total_gb: number | null;
      ram_total_gb: number;
      ram_available_gb: number;
      hf_token_configured: boolean;
      transformers_installed: boolean;
      torch_installed: boolean;
      estimated_model_size_gb: number;
      can_run_local_bf16: boolean;
      blocker_reasons: string[];
    };
  };
  security_tools: {
    clamav_cli: boolean;
    yara_python: boolean;
    presidio_analyzer: boolean;
    pymupdf: boolean;
    prompt_protection: boolean;
    pii_log_masking: boolean;
  };
  thresholds: Record<string, number>;
}

export interface DocumentSummary {
  document_id: string;
  filename: string;
  content_type: string;
  sha256: string;
  size_bytes: number;
  page_count: number;
  status: string;
  security_status: SecurityStatus;
  quarantined: boolean;
  model_used: string | null;
  is_mock_model: boolean;
  task: string;
  processing_time_ms: number;
  created_at: string | null;
  security?: {
    alerts?: string[];
    clamav_status?: string;
    clamav_details?: string;
    yara_status?: string;
    yara_matches?: Array<{ rule: string; severity: string; description: string; engine: string }>;
    pdf_active_content_flags?: string[];
    prompt_injection_detected?: boolean;
    prompt_injection_findings?: Array<{
      rule_id: string;
      severity: string;
      description: string;
      matched_text: string;
      location: string;
    }>;
  };
}

export interface BoundingBox {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  page_width?: number;
  page_height?: number;
}

export interface EvidenceItem {
  evidence_id: string;
  page_number: number;
  source_text: string;
  bbox: BoundingBox | null;
  crop_path: string | null;
  source_type: string;
  matched_ratio: number;
}

export interface ExtractedField {
  field_id: string;
  document_id: string;
  field_name: string;
  field_type: string;
  value: string | null;
  masked_value: string | null;
  page_number: number;
  criticality: string;
  decision: DecisionStatus;
  decision_codes: string[];
  decision_reasons: string[];
  overall_risk: number;
  risk: {
    overall_risk: number;
    image_quality_risk: number;
    disagreement_risk: number;
    crop_risk: number;
    evidence_risk: number;
    validation_risk: number;
    security_risk: number;
    confusable_risk: number;
    risk_factors: string[];
  };
  review_status?: string;
  verification: {
    verification_status?: string;
    ocr_execution_status?: string;
    ocr_value?: string | null;
    ocr_line_confidence?: number | null;
    ocr_engine?: string;
    ocr_shared_source?: boolean;
    normalized_value?: string | null;
    disagreement?: boolean;
    contradiction_details?: string[];
    independent_value: string | null;
    independent_method: string;
    shared_model: boolean;
    independent_agreement: number;
    crop_value: string | null;
    crop_agreement: number | null;
    crop_image_path: string | null;
    format_valid: boolean;
    format_errors: string[];
    cross_field_valid: boolean;
    cross_field_errors: string[];
    evidence_grounded: boolean;
    evidence_overlap: number;
    confusable_chars_detected: boolean;
    contradiction_detected: boolean;
    unreadable_detected: boolean;
    notes: string[];
  };
  evidence: EvidenceItem[];
  pii_detected: boolean;
  pii_types: string[];
  model_name: string;
  is_mock_model: boolean;
}

export interface ReviewItem {
  verification?: ExtractedField["verification"];
  review_id: string;
  document_id: string;
  field_id: string;
  field_name: string;
  model_value: string | null;
  model_decision: DecisionStatus;
  independent_value: string | null;
  crop_value: string | null;
  overall_risk: number;
  status: "PENDING" | "RESOLVED";
  reviewer_action: string | null;
  reviewer_value: string | null;
  reviewer_name: string | null;
  reviewer_notes: string;
  evidence: EvidenceItem[];
  decision_reasons: string[];
  page_number: number;
  created_at: string | null;
  reviewed_at: string | null;
}

export interface DashboardSummary {
  total_documents: number;
  quarantined_documents: number;
  total_fields: number;
  accepted_fields: number;
  review_fields: number;
  abstained_fields: number;
  pending_reviews: number;
  security_alerts: number;
  benchmark_silent_errors: number | null;
  benchmark_silent_error_rate: number | null;
  benchmark_is_mock: boolean | null;
  recent_documents: DocumentSummary[];
}

export interface EvaluationMetrics {
  total_evaluated_fields: number;
  accepted_fields: number;
  review_fields: number;
  abstained_fields: number;
  correct_accepted: number;
  incorrect_accepted: number;
  accepted_answer_accuracy: number;
  exact_match_accuracy?: number;
  precision?: number;
  recall?: number;
  f1_score?: number;
  coverage: number;
  review_rate: number;
  abstention_rate: number;
  quarantine_rate?: number;
  silent_error_rate: number;
  conditional_error_rate: number;
  ece?: number;
  field_extraction_accuracy: number;
  false_acceptance_rate: number;
  verification_error_detection_rate: number;
  security_test_pass_rate: number | null;
  avg_latency_ms: number;
}

export interface EvaluationReport {
  run_id: string;
  timestamp?: string;
  created_at?: string;
  dataset: string;
  split: string;
  model_name: string;
  is_mock_model: boolean;
  honesty_notice?: string;
  total_samples: number;
  summary: {
    e1_silent_errors?: number;
    e1_silent_error_rate?: number;
    e5_silent_errors: number;
    e5_silent_error_rate: number;
    silent_error_reduction_pct?: number;
    e5_accepted_accuracy: number;
    e5_coverage: number;
    e5_review_rate: number;
    e5_abstention_rate: number;
    e5_security_pass_rate: number | null;
  };
  experiments: Array<{ id: string; label: string; metrics: EvaluationMetrics }>;
  per_category_e5?: Record<string, EvaluationMetrics>;
  risk_coverage_curve: Array<{
    threshold: number;
    coverage: number;
    silent_error_rate: number;
    conditional_error_rate: number;
    accepted_accuracy: number;
    accepted_count: number;
  }>;
}
