import {useState} from "react";
import {
  Activity, ArrowRight, ArrowUpRight, BrainCircuit, CircleCheck, CircleDashed, ClipboardList,
  FileStack, FileText, Files, RefreshCw, ScanText, Server, ShieldCheck, Upload, Clock3,
} from "lucide-react";
import type { PageId } from "../App";
import { SecurityBadge } from "../components/StatusBadge";
import { patramStatus } from "../components/PatramStatus";
import type { DashboardSummary, SystemStatus } from "../types/api";

interface Props {
  summary: DashboardSummary | null;
  system: SystemStatus | null;
  onNavigate: (page: PageId, docId?: string, sample?: boolean) => void;
  onPanel: (name: "system" | "search") => void;
  onRefresh: () => Promise<void>;
}

export function EmptyDocuments({title, text, onUpload}: {title: string; text: string; onUpload?: () => void}) {
  return <div className="empty-documents">
    <svg width="128" height="91" viewBox="0 0 136 96" fill="none" aria-hidden="true">
      <ellipse cx="69" cy="85" rx="49" ry="5" fill="#edf3ff"/>
      <path d="M31 31Q31 27 37 27H55L64 35H98Q104 35 104 40V78H31Z" fill="#b3ceff" stroke="#749efb" strokeWidth="1.4"/>
      <g transform="rotate(-12 62 40)">
        <rect x="44" y="20" width="43" height="54" rx="4" fill="#edf5ff" stroke="#a6c1fa" strokeWidth="1.5"/>
      </g>
      <g transform="rotate(8 74 38)">
        <path d="M57 12H84L98 26V67H52V17Q52 12 57 12Z" fill="#fff" stroke="#8eb2f9" strokeWidth="1.5"/>
        <path d="M84 12V23Q84 26 87 26H98" fill="#dfeaff" stroke="#8eb2f9" strokeWidth="1.5"/>
        <path d="M61 26H75M61 34H87M61 41H83" stroke="#b4cbfa" strokeWidth="3.4" strokeLinecap="round"/>
      </g>
      <path d="M36 45H105Q110 45 108 51L101 78Q100 83 94 83H37Q31 83 31 78L26 51Q25 45 31 45H36Z" fill="#dceaff" stroke="#80a9f6" strokeWidth="1.6"/>
      <path d="M60 58H75" stroke="#8eb4fd" strokeWidth="3.5" strokeLinecap="round"/>
      <path d="M18 25h8m-4 -4v8M110 20h7m-3.5 -3.5v7M13 63h7m-3.5 -3.5v7" stroke="#88abf7" strokeWidth="1.8" strokeLinecap="round"/>
      <circle cx="122" cy="57" r="2.5" fill="#abc7ff"/><circle cx="38" cy="10" r="2" fill="#9bbaff"/>
    </svg>
    <h3>{title}</h3><p>{text}</p>
    {onUpload && <button className="btn btn-primary" onClick={onUpload}><Upload size={16}/> Upload document</button>}
  </div>;
}

export function OverviewPage({ summary: s, system, onNavigate, onPanel, onRefresh }: Props) {
  const [refreshing,setRefreshing] = useState(false);
  const metrics = [
    { label: "Total documents", value: s?.total_documents, icon: Files, color: "blue" },
    { label: "Accepted fields", value: s?.accepted_fields, icon: CircleCheck, color: "green" },
    { label: "Needs review", value: s?.review_fields, icon: ClipboardList, color: "orange" },
    { label: "Abstained fields", value: s?.abstained_fields, icon: CircleDashed, color: "purple" },
  ];
  const ocr = system?.ocr;
  const patram = system && patramStatus(system.model);
  const services = [
    {label:"Backend API", icon:Server, value:"Connected", tone:"ok"},
    {label:"OCR engine", icon:ScanText, value:ocr?.available ? ocr.engine === "rapidocr_onnxruntime" ? "RapidOCR" : ocr.engine : "Unavailable", tone:ocr?.available ? "ok" : "off"},
    {label:"Security scanner", icon:ShieldCheck, value:system?.security_tools.yara_python ? "YARA" : "Basic checks", tone:system?.security_tools.yara_python ? "ok" : "warn"},
    {label:"Patram 1.5", icon:BrainCircuit, value:patram?.label, tone:patram?.tone},
  ];
  return <div className="overview">
    <section className="hero">
      <div className="hero-copy">
        <h1>Document verification</h1>
        <p>Extract key fields, verify evidence, and review discrepancies.</p>
        <div className="hero-actions">
          <button className="btn btn-primary" onClick={() => onNavigate("upload")}><Upload size={17}/> Upload document</button>
          <button className="btn" onClick={() => onNavigate("upload",undefined,true)}><FileText size={17}/> Try a sample</button>
        </div>
      </div>
      <img className="hero-art" src="/verification.svg" alt="" />
    </section>

    <div className="metrics">
      {metrics.map(({icon:Icon, label, value, color}) => <div className="card metric" key={label}>
        <span className={"metric-icon "+ color}><Icon size={24}/></span>
        <div><p>{label}</p><strong>{value?.toLocaleString() ?? "—"}</strong></div>
      </div>)}
    </div>

    <div className="overview-grid">
      <section className="card dashboard-panel">
        <div className="panel-heading">
          <h2>Recent documents</h2>
          {s?.recent_documents.length ? <button className="text-link" onClick={() => onPanel("search")}>View all <ArrowRight size={15}/></button> :
            <button title="Refresh documents" aria-label="Refresh documents" className="icon-btn" disabled={refreshing}
              onClick={async () => {setRefreshing(true); await onRefresh();setRefreshing(false)}}>
              <RefreshCw size={16} className={refreshing ? "spin" : ""}/>
            </button>}
        </div>
        {!s ? <div className="empty-documents">Waiting for document data…</div> :
          !s.recent_documents.length ? <EmptyDocuments title="No documents yet" text="Your recent uploads will appear here."/> :
          <div className="document-list">
            {s.recent_documents.map(d => <button key={d.document_id} className="file-link" onClick={() => onNavigate("results", d.document_id)}>
              <span className="file-icon"><FileText size={19}/></span>
              <span className="file-info"><b>{d.filename}</b><small>{d.task.replace(/_/g," ")} · {d.status.toLowerCase()} · {Math.round(d.processing_time_ms)} ms</small></span>
              <SecurityBadge status={d.security_status}/><ArrowUpRight size={16}/>
            </button>)}
          </div>}
      </section>
      <section className="card dashboard-panel status-card">
        <div className="panel-heading"><h2>System status</h2><Activity size={19}/></div>
        <div className="services">
          {services.map(({label,icon: Icon, value, tone}) => <div key={label} className="service">
            <Icon size={18}/><span>{label}</span><small className={system ? tone : "off"}>{system ? value : "Unknown"}</small>
          </div>)}
        </div>
        <button className="text-link panel-link" onClick={() => onPanel("system")}>Patram and system details <ArrowRight size={15}/></button>
      </section>
    </div>
    <button className="card benchmark-strip" onClick={() => onNavigate("benchmark")}>
      <span className="bench-title"><FileStack size={19}/> Latest benchmark {s?.benchmark_is_mock && <span className="badge badge-muted">Simulated</span>}</span>
      {s?.benchmark_silent_errors != null ? <span className="bench-values">
        <span>Silent errors <b>{s.benchmark_silent_errors}</b></span>
        <span>Error rate <b>{s.benchmark_silent_error_rate != null ? (100*s.benchmark_silent_error_rate).toFixed(2)+"%" : "—"}</b></span>
      </span> : <span className="bench-values"><Clock3 size={16}/> No runs yet</span>}
      <span className="text-link">View benchmarks <ArrowRight size={15}/></span>
    </button>
  </div>;
}
