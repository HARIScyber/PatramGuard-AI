import { useEffect, useRef, useState } from "react";
import { ArrowRight, Check, CloudUpload, FileCheck2, FileText, Loader2, X } from "lucide-react";
import { api } from "../services/api";

interface Props {
  onProcessed: (docId: string) => void;
  sample?: boolean;
}

const TASKS = [
  { id: "invoice_extraction", label: "Invoice" },
  { id: "receipt_extraction", label: "Receipt" },
  { id: "certificate_extraction", label: "Certificate" },
  { id: "general_extraction", label: "General document" },
  { id: "identity_extraction", label: "Identity document" },
  { id: "form_extraction", label: "Form" },
  { id: "document_vqa", label: "Ask a question" },
];

export function UploadPage({ onProcessed, sample = false }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState("");
  const [task, setTask] = useState("invoice_extraction");
  const [question, setQuestion] = useState("");
  const [dragging, setDragging] = useState(false);
  const [stage, setStage] = useState("");
  const [error, setError] = useState("");
  const busy = !!stage;
  const ask = task === "document_vqa";

  async function useInvoice() {
    setStage("Loading sample invoice…");
    setError("");
    try {
      const response = await fetch("/samples/invoice.pdf");
      if (!response.ok || !response.headers.get("content-type")?.includes("pdf")) throw Error();
      setFile(new File([await response.blob()], "sample-invoice.pdf", {type:"application/pdf"}));
      setTask("invoice_extraction");
    } catch {
      setError("Could not load the sample. Choose a file or try again.");
    } finally { setStage(""); }
  }
  useEffect(() => { if (sample) void useInvoice(); }, [sample]);
  useEffect(() => {
    if (!file?.type.startsWith("image/")) { setPreview("");return; }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  function pickFile(f?: File) {
    if (busy || !f) return;
    if (!/\.(pdf|jpe?g|png)$/i.test(f.name) || f.size > 25*1024*1024 || !f.size) {
      setFile(null);
      setError("Choose a nonempty PDF, JPG, or PNG file up to 25 MB.");
      return;
    }
    setError("");
    setFile(f);
  }

  async function runPipeline() {
    if (!file || busy) return;
    setError("");
    try {
      setStage("Uploading and checking the file…");
      const doc = await api.uploadDocument(file, task, false);
      setStage("Scanning pages and verifying fields…");
      await api.extractDocument(doc.document_id, task, ask ? question : undefined);
      onProcessed(doc.document_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally { setStage(""); }
  }

  return <div>
    <div className="page-header">
      <div><h1 className="page-title">Upload document</h1>
        <p className="page-desc">Choose a file and tell PatramGuard what to extract.</p></div>
    </div>
    {error && <div className="alert-box alert-error" role="alert">{error}</div>}
    <div className="grid-2 upload-grid">
      <section className="card">
        <h2 className="card-title">Source document</h2>
        <input ref={inputRef} type="file" accept=".pdf,.jpg,.jpeg,.png" hidden
          onChange={e => {pickFile(e.target.files?.[0]); e.target.value = ""}}/>
        <button type="button" disabled={busy} className={`dropzone ${dragging ? "dragging" : ""}`}
          onDragOver={e => {e.preventDefault();setDragging(true)}} onDragLeave={() => setDragging(false)}
          onDrop={e => {e.preventDefault();setDragging(false);pickFile(e.dataTransfer.files[0])}}
          onClick={() => inputRef.current?.click()}>
          {preview ? <img src={preview} alt="Document preview"/> :
            <span className="upload-icon">{file ? <FileCheck2 size={32}/> : <CloudUpload size={32}/>}</span>}
          <strong>{file ? file.name : "Drop a document here"}</strong>
          <span className="muted">{file ? (file.size/1024).toFixed(1)+" KB" : "PDF, JPG, or PNG · Up to 25 MB"}</span>
          <span className="btn">{file ? "Change file" : "Browse files"}</span>
        </button>
        {file ? <button className="text-link under-drop" disabled={busy} onClick={() => setFile(null)}><X size={16}/> Remove file</button>
          : <button className="text-link under-drop" disabled={busy} onClick={useInvoice}><FileText size={16}/> Use a sample invoice</button>}
      </section>
      <section className="card settings-card">
        <h2 className="card-title">Verification settings</h2>
        <label htmlFor="task">Document type</label>
        <select id="task" disabled={busy} className="select" value={task} onChange={e=>setTask(e.target.value)}>
          {TASKS.map(t=><option key={t.id} value={t.id}>{t.label}</option>)}
        </select>
        {ask && <><label htmlFor="question">Question</label>
          <input id="question" disabled={busy} className="input" placeholder="What is the invoice total?" value={question} onChange={e=>setQuestion(e.target.value)}/></>}
        <div className="steps">
          <strong>What happens next</strong>
          {["Check the file for security issues", "Read the text and extract key fields", "Compare values with the source", "Flag uncertain fields for review"].map(step =>
            <span key={step}><Check size={15}/>{step}</span>)}
        </div>
        <button className="btn btn-primary" disabled={!file || busy || (ask && !question.trim())} onClick={runPipeline}>
          {busy ? <><Loader2 size={17} className="spin"/>{stage}</> : <>Verify document <ArrowRight size={17}/></>}
        </button>
      </section>
    </div>
  </div>;
}
