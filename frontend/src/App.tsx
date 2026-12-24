import { useEffect, useState } from "react";
import {
  BarChart3,
  CheckSquare,
  FileSearch,
  LayoutDashboard,
  ScanEye,
  Shield,
  ShieldAlert,
  Upload,
} from "lucide-react";
import { BenchmarkPage } from "./pages/BenchmarkPage";
import { EvidencePage } from "./pages/EvidencePage";
import { OverviewPage } from "./pages/OverviewPage";
import { ResultsPage } from "./pages/ResultsPage";
import { ReviewPage } from "./pages/ReviewPage";
import { SecurityPage } from "./pages/SecurityPage";
import { UploadPage } from "./pages/UploadPage";
import { api } from "./services/api";
import type { DashboardSummary, SystemStatus } from "./types/api";

type PageId = "overview" | "upload" | "results" | "evidence" | "security" | "review" | "benchmark";

export default function App() {
  const [page, setPage] = useState<PageId>("overview");
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [system, setSystem] = useState<SystemStatus | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);

  const refresh = async () => {
    try {
      const [sum, sys] = await Promise.all([api.dashboardSummary(), api.systemStatus()]);
      setSummary(sum);
      setSystem(sys);
      setApiError(null);
    } catch (err) {
      setSystem(null);
      setApiError(err instanceof Error ? err.message : "Backend API unreachable");
    }
  };

  useEffect(() => {
    refresh();
  }, []);

  const navItems: Array<{ id: PageId; label: string; icon: JSX.Element; badge?: number }> = [
    { id: "overview", label: "Overview", icon: <LayoutDashboard size={16} /> },
    { id: "upload", label: "Document Upload", icon: <Upload size={16} /> },
    { id: "results", label: "Extraction Results", icon: <FileSearch size={16} /> },
    { id: "evidence", label: "Evidence Viewer", icon: <ScanEye size={16} /> },
    { id: "security", label: "Security Center", icon: <ShieldAlert size={16} /> },
    {
      id: "review",
      label: "Human Review",
      icon: <CheckSquare size={16} />,
      badge: summary?.pending_reviews ? summary.pending_reviews : undefined,
    },
    { id: "benchmark", label: "Benchmark", icon: <BarChart3 size={16} /> },
  ];

  const model = system?.model;

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">
            <Shield size={19} />
          </div>
          <div>
            <div className="brand-title">PatramGuard AI</div>
            <div className="brand-sub">Self-Verifying Doc Intel</div>
          </div>
        </div>

        <nav className="nav-list">
          {navItems.map((item) => (
            <button
              key={item.id}
              className={`nav-item ${page === item.id ? "active" : ""}`}
              onClick={() => setPage(item.id)}
            >
              {item.icon}
              <span>{item.label}</span>
              {item.badge !== undefined && <span className="nav-badge">{item.badge}</span>}
            </button>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div className="mono">{system ? `v${system.version} · ` : ""}Local MVP</div>
          <div style={{ marginTop: 3 }}>BharatGen Patram 1.5 – 7B Adapter</div>
        </div>
      </aside>

      <main className="main-area">
        <div className={`model-banner ${model?.real_patram_inference ? "real" : "mock"}`}>
          <strong>{model ? `Execution mode: ${model.execution_mode}` : "Runtime status"}</strong>
          <span>
            {!model ? (apiError ? "Unavailable" : "Checking…")
              : model.is_mock ? "Test-only extraction. Patram inference is off."
              : model.inference_configured ? "Patram configured. Check each document for inference results."
              : "Patram unavailable."}
          </span>
        </div>

        {apiError && (
          <div style={{ padding: "12px 28px 0" }}>
            <div className="alert-box alert-error">
              Backend connection error: {apiError}. Start FastAPI with{" "}
              <code className="mono">uvicorn backend.main:app --reload</code>.
            </div>
          </div>
        )}

        <div className="page-content">
          {page === "overview" && (
            <OverviewPage
              summary={summary}
              system={system}
              onNavigate={(p, docId) => {
                if (docId) setSelectedDocId(docId);
                setPage(p as PageId);
              }}
            />
          )}
          {page === "upload" && (
            <UploadPage
              onProcessed={(docId) => {
                setSelectedDocId(docId);
                refresh();
                setPage("results");
              }}
            />
          )}
          {page === "results" && (
            <ResultsPage
              selectedDocId={selectedDocId}
              onSelectDoc={setSelectedDocId}
              onOpenEvidence={(id) => {
                setSelectedDocId(id);
                setPage("evidence");
              }}
            />
          )}
          {page === "evidence" && (
            <EvidencePage selectedDocId={selectedDocId} onSelectDoc={setSelectedDocId} />
          )}
          {page === "security" && <SecurityPage system={system} />}
          {page === "review" && <ReviewPage onUpdated={refresh} />}
          {page === "benchmark" && <BenchmarkPage onUpdated={refresh} />}
        </div>
      </main>
    </div>
  );
}
