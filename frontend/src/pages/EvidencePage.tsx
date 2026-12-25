import { EmptyDocuments } from "./OverviewPage";
import { useEffect, useState } from "react";
import { DecisionBadge, RiskBar } from "../components/StatusBadge";
import { api } from "../services/api";
import type { DocumentSummary } from "../types/api";

interface Props {
  onUpload: () => void;
  selectedDocId: string | null;
  onSelectDoc: (id: string) => void;
}

export function EvidencePage({ selectedDocId, onSelectDoc, onUpload }: Props) {
  const [docs, setDocs] = useState<DocumentSummary[]>([]);
  const [data, setData] = useState<Awaited<ReturnType<typeof api.getEvidence>> | null>(null);
  const [activeFieldIdx, setActiveFieldIdx] = useState(0);

  useEffect(() => {
    api.listDocuments().then((r) => {
      setDocs(r.documents);
      if (!selectedDocId && r.documents[0]) onSelectDoc(r.documents[0].document_id);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!selectedDocId) return;
    api.getEvidence(selectedDocId).then((res) => {
      setData(res);
      setActiveFieldIdx(0);
    });
  }, [selectedDocId]);

  const item = data?.evidence_items[activeFieldIdx];
  const bbox = item?.evidence[0]?.bbox;
  const page = data?.pages.find((p) => p.page_number === (item?.page_number ?? 1)) ?? data?.pages[0];

  const overlayStyle =
    bbox && page && page.width > 0 && page.height > 0
      ? {
          left: `${(bbox.x1 / (bbox.page_width || page.width)) * 100}%`,
          top: `${(bbox.y1 / (bbox.page_height || page.height)) * 100}%`,
          width: `${((bbox.x2 - bbox.x1) / (bbox.page_width || page.width)) * 100}%`,
          height: `${((bbox.y2 - bbox.y1) / (bbox.page_height || page.height)) * 100}%`,
        }
      : null;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Evidence Viewer</h1>
          <p className="page-desc">
            Inspect original document pages with bounding-box grounding, enhanced crops, and side-by-side readings.
          </p>
        </div>
        <select
          className="select"
          style={{ width: 280 }}
          value={selectedDocId ?? ""}
          onChange={(e) => onSelectDoc(e.target.value)}
        >
          {docs.length === 0 && <option value="">No documents yet</option>}
          {docs.map((d) => (
            <option key={d.document_id} value={d.document_id}>
              {d.filename}
            </option>
          ))}
        </select>
      </div>

      {!data || !page ? (
        <EmptyDocuments title="No page evidence available" text="Verify a document to inspect its source pages and field locations." onUpload={onUpload}/>
      ) : (
        <div className="grid-2" style={{ gridTemplateColumns: "1.35fr 1fr" }}>
          <div className="card">
            <div className="card-title">
              <span>
                Page {page.page_number} ({page.width}×{page.height})
              </span>
              <span className="badge badge-info">
                Quality: {page.quality_score.toFixed(2)} ({page.quality_grade})
              </span>
            </div>
            <div className="bbox-stage">
              <img src={page.image_url} alt={`Document page ${page.page_number}`} />
              {overlayStyle && <div className="bbox-overlay" style={overlayStyle} />}
            </div>
          </div>

          <div style={{ display: "grid", gap: 14, alignContent: "start" }}>
            <div className="card">
              <div className="card-title">Select Field ({data.evidence_items.length})</div>
              <div style={{ display: "grid", gap: 6, maxHeight: 240, overflowY: "auto" }}>
                {data.evidence_items.map((it, idx) => (
                  <button
                    key={it.field_id}
                    className={`btn ${idx === activeFieldIdx ? "btn-primary" : ""}`}
                    style={{ justifyContent: "space-between", width: "100%" }}
                    onClick={() => setActiveFieldIdx(idx)}
                  >
                    <span className="mono">{it.field_name}</span>
                    <span className="small">{it.decision}</span>
                  </button>
                ))}
              </div>
            </div>

            {item && (
              <div className="card">
                <div className="card-title">
                  <span className="mono">{item.field_name}</span>
                  <DecisionBadge decision={item.decision} />
                </div>
                <div style={{ display: "grid", gap: 8 }} className="small">
                  <div>
                    <span className="muted">Extracted Value:</span>{" "}
                    <strong className="mono">{item.value ?? "null"}</strong>
                  </div>
                  <div>
                    <span className="muted">Independent Reading:</span>{" "}
                    <span className="mono">{item.independent_value ?? "not found"}</span>{" "}
                    ({item.independent_agreement !== null ? `${Math.round(item.independent_agreement * 100)}%` : "n/a"})
                  </div>
                  <div>
                    <span className="muted">Crop Re-Read:</span>{" "}
                    <span className="mono">{item.crop_value ?? "n/a"}</span>
                  </div>
                  <div>
                    <span className="muted">Calibrated Risk:</span>
                    <div style={{ marginTop: 4 }}>
                      <RiskBar value={item.overall_risk} />
                    </div>
                  </div>
                  {item.evidence[0]?.source_text && (
                    <div>
                      <span className="muted">Source Evidence Text:</span>
                      <div className="mono" style={{ background: "var(--bg-input)", padding: 8, borderRadius: 6, marginTop: 4 }}>
                        {item.evidence[0].source_text}
                      </div>
                    </div>
                  )}
                  {item.crop_url && (
                    <div>
                      <span className="muted">Enhanced Evidence Crop (2× CLAHE):</span>
                      <div style={{ marginTop: 6, padding: 6, background: "#fff", borderRadius: 6, display: "inline-block" }}>
                        <img src={item.crop_url} alt="Field crop" style={{ maxWidth: "100%", maxHeight: 120 }} />
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
