import { useEffect, useRef, useState } from "react";
import {
  ArrowUpRight, Bell, ChartNoAxesCombined, ChevronDown, ChevronRight, CircleHelp,
  ClipboardCheck, FileSearch, FileText, LayoutDashboard, Menu, PanelLeft,
  ScanLine, Search, ShieldCheck, Upload, X, BookOpen, ArrowRight, Cpu,
} from "lucide-react";
import { BenchmarkPage } from "./pages/BenchmarkPage";
import { EvidencePage } from "./pages/EvidencePage";
import { OverviewPage } from "./pages/OverviewPage";
import { ResultsPage } from "./pages/ResultsPage";
import { ReviewPage } from "./pages/ReviewPage";
import { SecurityPage } from "./pages/SecurityPage";
import { UploadPage } from "./pages/UploadPage";
import { api } from "./services/api";
import { PatramStatus, patramStatus } from "./components/PatramStatus";
import type { DashboardSummary, DocumentSummary, SystemStatus } from "./types/api";

const navigation = [
  {id: "overview", label: "Overview", icon: LayoutDashboard},
  {id: "upload", label: "Upload document", icon: Upload},
  {id: "results", label: "Extraction results", icon: FileSearch},
  {id: "evidence", label: "Evidence viewer", icon: ScanLine},
  {id: "review", label: "Review queue", icon: ClipboardCheck},
  {id: "security", label: "Security center", icon: ShieldCheck},
  {id: "benchmark", label: "Benchmarks", icon: ChartNoAxesCombined},
] as const;
export type PageId = typeof navigation[number]["id"];
const panels = {search: "Find a document", system: "System details", help: "Workspace guide", alerts: "Notifications"};
type Panel = keyof typeof panels;

function DocumentSearch({onOpen}: {onOpen: (id: string) => void}) {
  const [docs, setDocs] = useState<DocumentSummary[]>();
  const [query, setQuery] = useState("");
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    api.listDocuments().then(r => setDocs(r.documents)).catch(() => setFailed(true));
  }, []);
  const matches = docs?.filter(d => [d.filename, d.document_id, d.task].join(" ").toLowerCase().includes(query.trim().toLowerCase()));
  return <>
    <div className="search-input"><Search size={18}/><input autoFocus placeholder="Search by file name, ID, or task" aria-label="Search documents"
      value={query} onChange={event => setQuery(event.target.value)}
      onKeyDown={e => {if(e.key === "Enter" && matches?.length) onOpen(matches[0].document_id)}} /></div>
    <div className="search-results">
      {matches?.map(d => <button className="file-link" key={d.document_id} onClick={() => onOpen(d.document_id)}>
        <FileText size={18}/><span>{d.filename}<small>{d.task.replace(/_/g," ")} · {d.status}</small></span><ChevronRight size={16}/>
      </button>)}
      {!matches?.length && <p className="muted">{failed ? "Could not load documents." : !docs ? "Loading documents…" : docs.length ? "No matching documents." : "Your documents will appear here after upload."}</p>}
    </div>
  </>;
}

function Runtime({system, refresh}: {system: SystemStatus | null; refresh: () => Promise<void>}) {
  if (!system) return <p>System details are unavailable.</p>;
  const {model, security_tools: tools, ocr} = system;
  return <>
    <PatramStatus model={model} refresh={refresh}/>
    <dl className="details-list">
      <div><dt>Backend</dt><dd>{system.service} v{system.version}</dd></div>
      <div><dt>OCR engine</dt><dd>{ocr?.available ? ocr.engine + " " + ocr.version : "Unavailable"}</dd></div>
      <div><dt>Target model</dt><dd>{model.model_id}</dd></div>
      <div><dt>Reader</dt><dd>{model.active_adapter}</dd></div>
      <div><dt>Hardware</dt><dd>{model.hardware.gpu_name || "CPU"} · {model.hardware.ram_total_gb} GB RAM</dd></div>
      <div><dt>File checks</dt><dd>{tools.yara_python ? "YARA" : "Pattern matching"} · ClamAV {tools.clamav_cli ? "available" : "unavailable"}</dd></div>
      <div><dt>Personal data</dt><dd>{tools.presidio_analyzer ? "Presidio" : "Pattern matching"}</dd></div>
    </dl>
    {model.execution_mode !== "real_patram_vllm" && !!model.hardware.blocker_reasons.length && <details><summary>Local model requirements</summary>
      <ul>{model.hardware.blocker_reasons.map(reason => <li key={reason}>{reason}</li>)}</ul>
    </details>}
    {system.workspace_login && <form method="post" action="/workspace/logout">
      <button type="submit" className="btn">Sign out</button>
    </form>}
  </>;
}

export default function App() {
  const [page, setPage] = useState<PageId>("overview");
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [system, setSystem] = useState<SystemStatus | null>(null);
  const [apiError, setApiError] = useState(false);
  const [panel, setPanel] = useState<Panel | null>(null);
  const [collapsed, setCollapsed] = useState(false);
  const [drawer, setDrawer] = useState(false);
  const [sample, setSample] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const menu = useRef<HTMLElement>(null);
  const current = navigation.find(i => i.id === page)!;

  async function refresh() {
    try {
      const [sum, sys] = await Promise.all([api.dashboardSummary(), api.systemStatus()]);
      setSummary(sum);
      setSystem(sys);
      setApiError(false);
    } catch {
      setApiError(true);
      setSystem(null);
    }
  }
  useEffect(() => {
    const check = system?.model.verification;
    if (!check || (check.state !== "active" && check.state !== "checking")) return;
    const delay = check.state === "checking" ? 4000 : Math.max(1, check.valid_for_seconds ?? 1) * 1000;
    const timer = window.setTimeout(refresh, delay);
    return () => window.clearTimeout(timer);
  }, [system]);
  useEffect(() => {
    refresh();
    function route() {
      const next = navigation.find(i => i.id === location.hash.slice(1));
      setPage(next?.id ?? "overview");
      setPanel(null);
      setDrawer(false);
      window.scrollTo(0, 0);
    }
    function keys(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setDrawer(false);
        setPanel("search");
      }
      if (e.key === "Escape") setDrawer(false);
    }
    route();
    window.addEventListener("hashchange", route);
    window.addEventListener("focus", refresh);
    window.addEventListener("keydown", keys);
    return () => {
      window.removeEventListener("hashchange", route);
      window.removeEventListener("focus", refresh);
      window.removeEventListener("keydown", keys);
    };
  }, []);
  useEffect(() => {
    if (panel) {
      dialog.current?.showModal();
      dialog.current?.querySelector("input")?.focus();
    } else dialog.current?.close();
  }, [panel]);
  useEffect(() => {
    if (drawer) menu.current?.querySelector("button")?.focus();
  }, [drawer]);

  function navigate(next: PageId, id?: string, useSample = false) {
    setPanel(null);
    setDrawer(false);
    setSample(useSample);
    if (id) setSelectedDocId(id);
    if (next === "overview") refresh();
    if (page !== next) location.hash = next;
  }
  const pending = summary?.pending_reviews ?? 0;
  const quarantined = summary?.quarantined_documents ?? 0;
  const mode = apiError ? "Offline" : !system ? "Checking model status" : system.model.is_mock ? "Test mode" : "Patram · " + patramStatus(system.model).label;
  return (
    <div className={`app-shell${collapsed ? " compact" : ""}${drawer ? " drawer-open" : ""}`}>
      {drawer && <button className="backdrop" aria-label="Close menu" onClick={() => setDrawer(false)}/>}
      <aside ref={menu} className="sidebar" aria-label="Primary navigation">
        <button className="brand" onClick={() => navigate("overview")} aria-label="PatramGuard AI home">
          <img src="/mark.svg" alt="" width="36"/><span>PatramGuard <b>AI</b></span>
        </button>
        <nav>
          {navigation.map(({id,label,icon: Icon}, index) => (
            <div key={id}>
              {(index === 0 || index === 5) && <div className="nav-label">{index ? "Insights" : "Workspace"}</div>}
              <button className="nav-item" aria-current={page === id ? "page" : undefined}
                aria-label={label} title={label} onClick={() => navigate(id)}>
                <Icon size={19}/><span>{label}</span>
                {id === "review" && pending > 0 && <span className="nav-badge">{pending}</span>}
              </button>
            </div>
          ))}
        </nav>
        <div className="sidebar-footer">
          <button className="nav-item" aria-label="Workspace guide" title="Workspace guide" onClick={() => {setDrawer(false);setPanel("help")}}>
            <CircleHelp size={19}/><span>Help &amp; guide</span>
          </button>
          <a className="nav-item" aria-label="API documentation" title="API documentation" href="/docs" target="_blank" rel="noreferrer">
            <BookOpen size={19}/><span>API docs</span><ArrowUpRight size={15} className="end-icon"/>
          </a>
          <div className="sidebar-version"><Cpu size={16}/><span>Runtime environment</span><small>{system && "v"+system.version}</small></div>
        </div>
      </aside>
      <main className="main-area" ref={element => {if(element) element.inert = drawer}}>
        <header className="toolbar">
          <button className="icon-btn desktop-toggle" aria-label="Toggle sidebar" onClick={() => setCollapsed(!collapsed)}><PanelLeft size={19}/></button>
          <button className="icon-btn mobile-toggle" aria-label="Open menu" onClick={() => setDrawer(true)}><Menu size={22}/></button>
          <div className="crumb"><span>Workspace</span><ChevronRight size={15}/><strong>{current.label}</strong></div>
          <div className="toolbar-actions">
            <button className="search-trigger" aria-label="Search documents" onClick={() => setPanel("search")}>
              <Search size={17}/><span>Search documents</span><kbd>Ctrl K</kbd>
            </button>
            <button className="icon-btn" aria-label="Notifications" onClick={() => setPanel("alerts")}>
              <Bell size={20}/>{(pending > 0 || quarantined > 0) && <i/>}
            </button>
            <button className="workspace" aria-label="Workspace and system details" onClick={() => setPanel("system")}>
              <span className="avatar">PG</span><span>Workspace<small>{mode}</small></span><ChevronDown size={15}/>
            </button>
          </div>
        </header>
        <div className="page-content">
          {apiError && <div className="alert-box alert-error" role="alert">Cannot reach the backend. <button className="text-link" onClick={refresh}>Retry</button></div>}
          {page === "overview" && <OverviewPage summary={summary} system={system} onNavigate={navigate} onPanel={setPanel} onRefresh={refresh}/>}
          {page === "upload" && <UploadPage key={String(sample)} sample={sample} onProcessed={id => {refresh();navigate("results",id)}}/>}
          {page === "results" && <ResultsPage selectedDocId={selectedDocId} onSelectDoc={setSelectedDocId} onUpdated={refresh}
            onOpenEvidence={id => navigate("evidence",id)} onUpload={() => navigate("upload")}/>}
          {page === "evidence" && <EvidencePage selectedDocId={selectedDocId} onSelectDoc={setSelectedDocId} onUpload={() => navigate("upload")}/>}
          {page === "security" && <SecurityPage system={system}/>}
          {page === "review" && <ReviewPage onUpdated={refresh}/>}
          {page === "benchmark" && <BenchmarkPage onUpdated={refresh}/>}
        </div>
      </main>
      <dialog ref={dialog} onCancel={() => setPanel(null)} onClick={e => {if(e.target === e.currentTarget) setPanel(null)}} aria-labelledby="panel-title">
        {panel && <div className="dialog-body">
          <div className="panel-heading"><h2 id="panel-title">{panels[panel]}</h2><button aria-label="Close" className="icon-btn" onClick={() => setPanel(null)}><X size={20}/></button></div>
          {panel === "search" && <DocumentSearch onOpen={id => navigate("results",id)}/>}
          {panel === "system" && <Runtime system={system} refresh={refresh}/>}
          {panel === "alerts" && <>
            {pending + quarantined === 0 && <p className="muted">{summary ? "No pending reviews or quarantined documents." : "Waiting for workspace data."}</p>}
            {pending > 0 && <button className="file-link" onClick={() => navigate("review")}><ClipboardCheck size={18}/><span>Pending reviews · {pending}</span><ArrowRight size={16}/></button>}
            {quarantined > 0 && <button className="file-link" onClick={() => navigate("security")}><ShieldCheck size={18}/><span>Quarantined documents · {quarantined}</span><ArrowRight size={16}/></button>}
          </>}
          {panel === "help" && <div className="guide">
            <h3>1. Choose a document</h3><p>Upload a PDF, JPG, or PNG up to 25 MB. Choose the document type to guide extraction.</p>
            <h3>2. Inspect the evidence</h3><p>Open a document in Extraction results. Select Evidence viewer to compare a field with its location on the original page.</p>
            <h3>3. Resolve uncertain fields</h3><p>Use the review queue to accept, correct, or reject a value. The original prediction stays visible alongside your decision.</p>
            <button className="btn btn-primary" onClick={() => navigate("upload",undefined,true)}>Try a sample invoice <ArrowRight size={16}/></button>
          </div>}
        </div>}
      </dialog>
    </div>
  );
}
