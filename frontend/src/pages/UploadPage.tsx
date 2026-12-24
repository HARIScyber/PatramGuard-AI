import React, { useRef, useState } from "react";
import { FileCheck2, Loader2, Upload } from "lucide-react";
import { api } from "../services/api";

interface Props {
  onProcessed: (docId: string) => void;
}

const TASKS = [
  { id: "invoice_extraction", label: "Invoice Extraction" },
  { id: "receipt_extraction", label: "Receipt Extraction" },
  { id: "general_extraction", label: "General Key-Value Extraction" },
  { id: "identity_extraction", label: "Identity / KYC Fields" },
  { id: "form_extraction", label: "Structured Form Parsing" },
  { id: "document_vqa", label: "Document VQA (Ask Question)" },
];

export function UploadPage({ onProcessed }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [task, setTask] = useState("invoice_extraction");
  const [question, setQuestion] = useState("");
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [stage, setStage] = useState("");
  const [error, setError] = useState<string | null>(null);

  const pickFile = (f: File) => {
    setError(null);
    setFile(f);
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    if (f.type.startsWith("image/")) {
      setPreviewUrl(URL.createObjectURL(f));
    } else {
      setPreviewUrl(null);
    }
  };

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    if (e.dataTransfer.files?.[0]) pickFile(e.dataTransfer.files[0]);
  };

  const runPipeline = async () => {
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      setStage("Uploading & validating magic bytes, SHA-256, and PDF structure...");
      const doc = await api.uploadDocument(file, task, false);
      setStage("Running Security → Preprocessing → Extraction → Verification → Risk → Decision...");
      await api.extractDocument(doc.document_id, task, task === "document_vqa" ? question : undefined);
      setStage("Completed! Opening results...");
      onProcessed(doc.document_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setBusy(false);
      setStage("");
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Document Upload &amp; Processing</h1>
          <p className="page-desc">
            Upload a PDF, JPG, or PNG (max 25 MB). Every document passes strict file security,
            preprocessing, extraction, independent verification, and risk-gated decisioning.
          </p>
        </div>
      </div>

      {error && <div className="alert-box alert-error">{error}</div>}
      {stage && (
        <div className="alert-box alert-warn" style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Loader2 size={15} className="spin" /> {stage}
        </div>
      )}

      <div className="grid-2">
        <div className="card">
          <div className="card-title">1. Select Document</div>
          <div
            className={`dropzone ${dragging ? "dragging" : ""}`}
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={onDrop}
            onClick={() => inputRef.current?.click()}
          >
            <input
              ref={inputRef}
              type="file"
              accept=".pdf,.jpg,.jpeg,.png"
              style={{ display: "none" }}
              onChange={(e) => e.target.files?.[0] && pickFile(e.target.files[0])}
            />
            {file ? (
              <div>
                <FileCheck2 size={32} color="#10b981" />
                <div style={{ fontWeight: 600, marginTop: 10 }}>{file.name}</div>
                <div className="small muted mono" style={{ marginTop: 4 }}>
                  {(file.size / 1024).toFixed(1)} KB · {file.type || "document"}
                </div>
              </div>
            ) : (
              <div>
                <Upload size={32} color="#64748b" />
                <div style={{ fontWeight: 600, marginTop: 10 }}>Drag &amp; drop PDF, JPG, or PNG</div>
                <div className="small muted" style={{ marginTop: 4 }}>
                  or click to browse local files (never uploaded to external scanners)
                </div>
              </div>
            )}
          </div>

          {previewUrl && (
            <div style={{ marginTop: 14 }}>
              <div className="small muted" style={{ marginBottom: 6 }}>
                Local Preview
              </div>
              <img
                src={previewUrl}
                alt="Upload preview"
                style={{ maxWidth: "100%", maxHeight: 280, borderRadius: 8, border: "1px solid var(--border)" }}
              />
            </div>
          )}
        </div>

        <div className="card">
          <div className="card-title">2. Configure Extraction Task</div>
          <div style={{ display: "grid", gap: 14 }}>
            <div>
              <label className="small muted" style={{ display: "block", marginBottom: 5 }}>
                Task Profile
              </label>
              <select className="select" value={task} onChange={(e) => setTask(e.target.value)}>
                {TASKS.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.label}
                  </option>
                ))}
              </select>
            </div>

            {task === "document_vqa" && (
              <div>
                <label className="small muted" style={{ display: "block", marginBottom: 5 }}>
                  Question
                </label>
                <input
                  className="input"
                  placeholder="e.g. What is the total invoice amount?"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                />
              </div>
            )}

            <div className="alert-box" style={{ background: "var(--bg-input)", fontSize: 12 }}>
              <strong>Pipeline Stages Executed:</strong>
              <ol style={{ marginLeft: 18, marginTop: 6, color: "var(--text-secondary)", lineHeight: 1.7 }}>
                <li>SecurityAgent: Magic-byte, ClamAV (if installed), YARA, PDF active-content scan</li>
                <li>UnderstandingAgent: PyMuPDF rendering, OpenCV blur/skew/denoise/CLAHE</li>
                <li>SecurityAgent: Visible &amp; hidden white-text prompt-injection scan</li>
                <li>ExtractionAgent: Patram 1.5 adapter (or labelled test-only fallback)</li>
                <li>VerificationAgent: Independent read, format/math check, crop re-read</li>
                <li>RiskAgent &amp; DecisionAgent: ACCEPT / SEND_FOR_REVIEW / ABSTAIN</li>
              </ol>
            </div>

            <button className="btn btn-primary" disabled={!file || busy} onClick={runPipeline}>
              {busy ? "Processing..." : "Run PatramGuard Verification Pipeline"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
