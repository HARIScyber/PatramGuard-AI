import type {
  DashboardSummary,
  DocumentSummary,
  EvaluationReport,
  ExtractedField,
  ReviewItem,
  PatramVerification,
  SystemStatus,
} from "../types/api";

async function req<T>(url: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  if (init?.method && init.method !== "GET") headers.set("X-Workspace-Request", "1");
  const res = await fetch(url, { ...init, headers });
  if (res.status === 401 && res.headers.get("X-Workspace-Login") === "required") {
    window.location.replace("/");
    throw new Error("Workspace session expired. Sign in again.");
  }
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      detail = data.message || data.detail?.message ||
        (typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail)) || detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => req<{ status: string }>("/health"),
  systemStatus: () => req<SystemStatus>("/api/v1/system/status"),
  verifyPatram: () => req<PatramVerification>("/api/v1/system/patram/verify", { method: "POST" }),
  dashboardSummary: () => req<DashboardSummary>("/api/v1/dashboard/summary"),
  listDocuments: () => req<{ documents: DocumentSummary[] }>("/api/v1/documents"),
  uploadDocument: async (file: File, task: string, autoProcess = false) => {
    const fd = new FormData();
    fd.append("file", file);
    return req<DocumentSummary>(
      `/api/v1/documents/upload?auto_process=${autoProcess}&task=${encodeURIComponent(task)}`,
      { method: "POST", body: fd }
    );
  },
  extractDocument: (documentId: string, task: string, question?: string) =>
    req<{
      document: DocumentSummary;
      decision_counts: Record<string, number>;
      raw_model_response: string;
      audit_steps: Array<{ agent: string; stage: string; status: string; duration_ms: number; details: string }>;
      fields: ExtractedField[];
    }>(`/api/v1/documents/${documentId}/extract`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ task, question: question || null }),
    }),
  audit: (id: string) => req<{ audit_trail: Array<{ stage: string; status: string; created_at: string }> }>(
    `/api/v1/documents/${id}`
  ),
  getResults: (documentId: string) =>
    req<{
      document: DocumentSummary;
      decision_counts: Record<string, number>;
      raw_model_response: string;
      fields: ExtractedField[];
    }>(`/api/v1/documents/${documentId}/results`),
  getEvidence: (documentId: string) =>
    req<{
      document_id: string;
      pages: Array<{
        page_number: number;
        width: number;
        height: number;
        quality_score: number;
        quality_grade: string;
        image_url: string;
      }>;
      evidence_items: Array<{
        field_id: string;
        field_name: string;
        value: string | null;
        decision: string;
        overall_risk: number;
        page_number: number;
        independent_value: string | null;
        independent_agreement: number | null;
        crop_value: string | null;
        crop_agreement: number | null;
        crop_url: string | null;
        evidence: Array<{ source_text: string; bbox: { x1: number; y1: number; x2: number; y2: number; page_width?: number; page_height?: number } | null; matched_ratio: number }>;
      }>;
    }>(`/api/v1/documents/${documentId}/evidence`),
  deleteDocument: (documentId: string) =>
    req<{ deleted: boolean }>(`/api/v1/documents/${documentId}`, { method: "DELETE" }),
  securityEvents: () =>
    req<{
      events: Array<{
        id: number;
        document_id: string | null;
        event_type: string;
        severity: string;
        message: string;
        created_at: string;
      }>;
    }>("/api/v1/security/events"),
  promptTest: (text: string) =>
    req<{
      detected: boolean;
      severity: string;
      quarantine_recommended: boolean;
      findings: Array<{ rule_id: string; severity: string; description: string; matched_text: string; location: string }>;
    }>("/api/v1/security/prompt-test", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    }),
  listReviews: (status?: string) =>
    req<{ reviews: ReviewItem[]; pending_count: number }>(
      status ? `/api/v1/reviews?status=${encodeURIComponent(status)}` : "/api/v1/reviews"
    ),
  submitReview: (
    reviewId: string,
    payload: { action: "accept" | "correct" | "reject"; corrected_value?: string; reviewer_name: string; notes: string }
  ) =>
    req<ReviewItem>(`/api/v1/reviews/${reviewId}/decision`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  getEvaluations: () => req<{ latest: EvaluationReport | null; runs: EvaluationReport[] }>("/api/v1/evaluation/results"),
  runEvaluation: () =>
    req<EvaluationReport>("/api/v1/evaluation/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dataset: "stress_bench", split: "test", use_dev_calibration: true }),
    }),
};
