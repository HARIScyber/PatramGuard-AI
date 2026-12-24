import { useEffect, useState } from "react";
import { Trash2 } from "lucide-react";
import { DecisionBadge, RiskBar, SecurityBadge } from "../components/StatusBadge";
import { api } from "../services/api";
import type { DocumentSummary, ExtractedField } from "../types/api";

interface Props {
  selectedDocId: string | null;
  onSelectDoc: (id: string) => void;
  onOpenEvidence: (id: string) => void;
}

export function ResultsPage({ selectedDocId, onSelectDoc, onOpenEvidence }: Props) {
  const [docs, setDocs] = useState<DocumentSummary[]>([]);
  const [activeDoc, setActiveDoc] = useState<DocumentSummary | null>(null);
  const [fields, setFields] = useState<ExtractedField[]>([]);
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [filter, setFilter] = useState<string>("ALL");
  const [loading, setLoading] = useState(false);

  const loadList = async () => {
    const res = await api.listDocuments();
    setDocs(res.documents);
    const id = selectedDocId || res.documents[0]?.document_id;
    if (id) onSelectDoc(id);
  };

  useEffect(() => {
    loadList();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!selectedDocId) return;
    setLoading(true);
    api
      .getResults(selectedDocId)
      .then((r) => {
        setActiveDoc(r.document);
        setFields(r.fields);
        setCounts(r.decision_counts);
      })
      .finally(() => setLoading(false));
  }, [selectedDocId]);

  const filtered = fields.filter((f) => filter === "ALL" || f.decision === filter);

  const handleDelete = async (id: string) => {
    if (!confirm("Delete this document and its stored pages/crops?")) return;
    await api.deleteDocument(id);
    setActiveDoc(null);
    setFields([]);
    loadList();
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Extraction Results</h1>
          <p className="page-desc">
            Field-level decisions, verification status, evidence text, PII flags, and calibrated risk.
          </p>
        </div>
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <select
            className="select"
            style={{ width: 260 }}
            value={selectedDocId ?? ""}
            onChange={(e) => onSelectDoc(e.target.value)}
          >
            {docs.length === 0 && <option value="">No documents yet</option>}
            {docs.map((d) => (
              <option key={d.document_id} value={d.document_id}>
                {d.filename} ({d.security_status})
              </option>
            ))}
          </select>
          {activeDoc && (
            <>
              <a
                className="btn"
                style={{ textDecoration: "none" }}
                href={`/api/v1/documents/${activeDoc.document_id}/report`}
                download={`${activeDoc.document_id}_report.json`}
              >
                Download JSON
              </a>
              <button className="btn" onClick={() => onOpenEvidence(activeDoc.document_id)}>
                Evidence Viewer
              </button>
              <button className="btn btn-danger" onClick={() => handleDelete(activeDoc.document_id)}>
                <Trash2 size={14} />
              </button>
            </>
          )}
        </div>
      </div>

      {!activeDoc ? (
        <div className="empty-state">Upload a document first to inspect verified extraction results.</div>
      ) : (
        <>
          <div className="grid-4">
            <div className="card">
              <div className="kpi-label">Security Status</div>
              <SecurityBadge status={activeDoc.security_status} />
              <div className="kpi-sub mono">{activeDoc.sha256.slice(0, 14)}…</div>
            </div>
            <div className="card">
              <div className="kpi-label" style={{ color: "var(--accept)" }}>
                Accept
              </div>
              <div className="kpi-value" style={{ color: "var(--accept)" }}>
                {counts.ACCEPT ?? 0}
              </div>
            </div>
            <div className="card">
              <div className="kpi-label" style={{ color: "var(--review)" }}>
                Send For Review
              </div>
              <div className="kpi-value" style={{ color: "var(--review)" }}>
                {counts.SEND_FOR_REVIEW ?? 0}
              </div>
            </div>
            <div className="card">
              <div className="kpi-label" style={{ color: "var(--abstain)" }}>
                Abstain
              </div>
              <div className="kpi-value" style={{ color: "var(--abstain)" }}>
                {counts.ABSTAIN ?? 0}
              </div>
            </div>
          </div>

          {activeDoc.quarantined && (
            <div className="alert-box alert-error">
              <strong>Document Quarantined:</strong> Security policy blocked automatic acceptance.
              {(activeDoc.security?.alerts ?? []).map((a, i) => (
                <div key={i} className="small mono" style={{ marginTop: 4 }}>
                  • {a}
                </div>
              ))}
            </div>
          )}

          <div className="card">
            <div className="card-title">
              <span>Extracted Fields ({filtered.length})</span>
              <div style={{ display: "flex", gap: 6 }}>
                {["ALL", "ACCEPT", "SEND_FOR_REVIEW", "ABSTAIN", "QUARANTINED"].map((k) => (
                  <button
                    key={k}
                    className={`btn small ${filter === k ? "btn-primary" : ""}`}
                    onClick={() => setFilter(k)}
                  >
                    {k}
                  </button>
                ))}
              </div>
            </div>

            {loading ? (
              <div className="empty-state">Loading fields…</div>
            ) : filtered.length === 0 ? (
              <div className="empty-state">
                {activeDoc.quarantined
                  ? "No fields extracted because the document was quarantined before model inference."
                  : "No fields match the selected filter."}
              </div>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Field</th>
                      <th>Value</th>
                      <th>Decision</th>
                      <th>Risk</th>
                      <th>Verification</th>
                      <th>Evidence &amp; Reason</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filtered.map((f) => (
                      <tr key={f.field_id}>
                        <td>
                          <div style={{ fontWeight: 600 }} className="mono">
                            {f.field_name}
                          </div>
                          <div className="small muted">
                            p.{f.page_number} · {f.criticality}
                            {f.pii_detected && (
                              <span className="badge badge-info" style={{ marginLeft: 6 }}>
                                PII: {f.pii_types.join(",")}
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="mono">
                          {f.value ?? <span className="muted italic">null (abstained)</span>}
                          {f.pii_detected && f.masked_value && (
                            <div className="small muted">masked: {f.masked_value}</div>
                          )}
                        </td>
                        <td>
                          <DecisionBadge decision={f.decision} />
                        </td>
                        <td>
                          <RiskBar value={f.overall_risk} />
                        </td>
                        <td className="small">
                          <div>
                            <span className="muted">{f.verification.shared_model ? "Agreement:" : "Independent:"}</span>{" "}
                            <span className="mono">{(f.verification.independent_agreement * 100).toFixed(0)}%</span>
                            {f.verification.ocr_execution_status && (
                              <div className="muted" title={f.verification.ocr_engine}>OCR: {f.verification.ocr_execution_status}</div>
                            )}
                            {f.verification.shared_model && (
                              <span className="badge badge-muted" style={{ marginLeft: 5 }}>
                                shared
                              </span>
                            )}
                          </div>
                          <div>
                            <span className="muted">Crop:</span>{" "}
                            <span className="mono">
                              {f.verification.crop_agreement !== null
                                ? `${(f.verification.crop_agreement * 100).toFixed(0)}%`
                                : "n/a"}
                            </span>
                          </div>
                          <div>
                            <span className="muted">Format:</span>{" "}
                            {f.verification.format_valid ? "OK" : "FAIL"} ·{" "}
                            <span className="muted">Math/X:</span>{" "}
                            {f.verification.cross_field_valid ? "OK" : "FAIL"}
                          </div>
                        </td>
                        <td className="small" style={{ maxWidth: 320 }}>
                          {f.evidence[0]?.source_text && (
                            <div className="mono muted" style={{ marginBottom: 4 }}>
                              “{f.evidence[0].source_text.slice(0, 120)}”
                            </div>
                          )}
                          <div>{f.decision_reasons.join(" ")}</div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
