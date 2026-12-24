import { Activity, AlertTriangle, CheckCircle2, EyeOff, FileText, ShieldAlert } from "lucide-react";
import { SecurityBadge } from "../components/StatusBadge";
import type { DashboardSummary, SystemStatus } from "../types/api";

interface Props {
  summary: DashboardSummary | null;
  system: SystemStatus | null;
  onNavigate: (page: string, docId?: string) => void;
}

export function OverviewPage({ summary, system, onNavigate }: Props) {
  const s = summary;
  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Overview Dashboard</h1>
          <p className="page-desc">
            Real-time operational metrics from SQLite persistence and measured benchmark runs.
          </p>
        </div>
        <button className="btn btn-primary" onClick={() => onNavigate("upload")}>
          <FileText size={15} /> Upload Document
        </button>
      </div>

      <div className="grid-4">
        <div className="card">
          <div className="kpi-label">Documents Processed</div>
          <div className="kpi-value">{s?.total_documents ?? 0}</div>
          <div className="kpi-sub">
            {s?.quarantined_documents ?? 0} quarantined by security gate
          </div>
        </div>
        <div className="card">
          <div className="kpi-label" style={{ color: "var(--accept)" }}>
            <CheckCircle2 size={12} style={{ verticalAlign: "-1px" }} /> Accepted Fields
          </div>
          <div className="kpi-value" style={{ color: "var(--accept)" }}>
            {s?.accepted_fields ?? 0}
          </div>
          <div className="kpi-sub">Evidence-grounded &amp; low calibrated risk</div>
        </div>
        <div className="card">
          <div className="kpi-label" style={{ color: "var(--review)" }}>
            <AlertTriangle size={12} style={{ verticalAlign: "-1px" }} /> Review Required
          </div>
          <div className="kpi-value" style={{ color: "var(--review)" }}>
            {s?.review_fields ?? 0}
          </div>
          <div className="kpi-sub">{s?.pending_reviews ?? 0} pending human decision(s)</div>
        </div>
        <div className="card">
          <div className="kpi-label" style={{ color: "var(--abstain)" }}>
            <EyeOff size={12} style={{ verticalAlign: "-1px" }} /> Abstained Fields
          </div>
          <div className="kpi-value" style={{ color: "var(--abstain)" }}>
            {s?.abstained_fields ?? 0}
          </div>
          <div className="kpi-sub">Blocked, unreadable, or above risk ceiling</div>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-title">
            <span>
              <Activity size={15} style={{ verticalAlign: "-2px", marginRight: 6 }} />
              Latest Benchmark Silent Errors (E5)
            </span>
            {s?.benchmark_is_mock && <span className="badge badge-review">TEST-ONLY BENCH</span>}
          </div>
          {s?.benchmark_silent_errors !== null && s?.benchmark_silent_errors !== undefined ? (
            <div style={{ display: "flex", alignItems: "baseline", gap: 14 }}>
              <span className="kpi-value" style={{ color: s.benchmark_silent_errors === 0 ? "var(--accept)" : "var(--abstain)" }}>
                {s.benchmark_silent_errors}
              </span>
              <span className="muted">
                Silent error rate:{" "}
                <strong className="mono">
                  {((s.benchmark_silent_error_rate ?? 0) * 100).toFixed(2)}%
                </strong>
              </span>
            </div>
          ) : (
            <div className="empty-state small">
              No benchmark run recorded in DB yet. Run it from the Benchmark Dashboard.
            </div>
          )}
          <div style={{ marginTop: 14 }}>
            <button className="btn" onClick={() => onNavigate("benchmark")}>
              View Benchmark &amp; Risk-Coverage Curve
            </button>
          </div>
        </div>

        <div className="card">
          <div className="card-title">
            <span>
              <ShieldAlert size={15} style={{ verticalAlign: "-2px", marginRight: 6 }} />
              Model &amp; Runtime Readiness
            </span>
          </div>
          <div className="small" style={{ display: "grid", gap: 6 }}>
            <div>
              <span className="muted">Target Model:</span>{" "}
              <span className="mono">{system?.model.model_id ?? "bharatgenai/Patram1.5-7B"}</span>
            </div>
            <div>
              <span className="muted">Active Adapter:</span>{" "}
              <span className="mono">{system?.model.active_adapter ?? "loading..."}</span>
            </div>
            <div>
              <span className="muted">GPU / RAM:</span>{" "}
              <span className="mono">
                {system?.model.hardware.cuda_available
                  ? `${system.model.hardware.gpu_name} (${system.model.hardware.vram_total_gb} GB)`
                  : "No CUDA GPU"}
                {" · "}
                {system?.model.hardware.ram_total_gb ?? "?"} GB RAM
              </span>
            </div>
            <div>
              <span className="muted">OCR engine:</span>{" "}
              {system?.ocr.available ? `${system.ocr.engine} ${system.ocr.version}` : system?.ocr.reason || "Checking…"}
            </div>
            {system?.model.hardware.blocker_reasons.map(reason => (
              <div className="muted" key={reason}>{reason}</div>
            ))}
            <div>
              <span className="muted">Security Tools:</span>{" "}
              <span className="mono">
                YARA={system?.security_tools.yara_python ? "on" : "fallback"} · ClamAV=
                {system?.security_tools.clamav_cli ? "on" : "unavailable"} · Presidio=
                {system?.security_tools.presidio_analyzer ? "on" : "regex"}
              </span>
            </div>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-title">Recent Processing Activity</div>
        {!s || s.recent_documents.length === 0 ? (
          <div className="empty-state">
            No documents uploaded yet. Upload a PDF, JPG, or PNG to run the full 7-agent pipeline.
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Document</th>
                  <th>Task</th>
                  <th>Security</th>
                  <th>Status</th>
                  <th>Latency</th>
                  <th>Model</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {s.recent_documents.map((d) => (
                  <tr key={d.document_id}>
                    <td>
                      <div style={{ fontWeight: 600 }}>{d.filename}</div>
                      <div className="mono small muted">{d.document_id}</div>
                    </td>
                    <td className="mono small">{d.task}</td>
                    <td>
                      <SecurityBadge status={d.security_status} />
                    </td>
                    <td>
                      <span className="badge badge-info">{d.status}</span>
                    </td>
                    <td className="mono small">{d.processing_time_ms.toFixed(0)} ms</td>
                    <td>
                      {d.is_mock_model ? (
                        <span className="badge badge-review">MOCK FALLBACK</span>
                      ) : (
                        <span className="badge badge-accept">PATRAM 1.5</span>
                      )}
                    </td>
                    <td>
                      <button className="btn small" onClick={() => onNavigate("results", d.document_id)}>
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
