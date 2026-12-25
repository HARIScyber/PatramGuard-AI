import { useEffect, useState } from "react";
import { Check, Edit3, X } from "lucide-react";
import { DecisionBadge, RiskBar } from "../components/StatusBadge";
import { api } from "../services/api";
import type { ReviewItem } from "../types/api";

interface Props {
  onUpdated: () => void;
}

export function ReviewPage({ onUpdated }: Props) {
  const [items, setItems] = useState<ReviewItem[]>([]);
  const [filter, setFilter] = useState<"PENDING" | "RESOLVED" | "ALL">("PENDING");
  const [reviewerName, setReviewerName] = useState("analyst_1");
  const [drafts, setDrafts] = useState<Record<string, { value: string; notes: string }>>({});
  const [message, setMessage] = useState<string | null>(null);

  const load = async () => {
    const res = await api.listReviews(filter === "ALL" ? undefined : filter);
    setItems(res.reviews);
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filter]);

  const act = async (item: ReviewItem, action: "accept" | "correct" | "reject") => {
    const d = drafts[item.review_id] || { value: item.independent_value ?? item.model_value ?? "", notes: "" };
    setMessage(null);
    try {
      await api.submitReview(item.review_id, {
        action,
        corrected_value: action === "correct" ? d.value : undefined,
        reviewer_name: reviewerName || "reviewer",
        notes: d.notes,
      });
      setMessage(`Recorded reviewer action '${action}' for ${item.field_name} (kept separate from model decision).`);
      await load();
      onUpdated();
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Failed to save decision.");
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Human Review Queue</h1>
          <p className="page-desc">
            Review uncertain, conflicting, or abstained fields. Reviewer decisions are persisted separately from model outputs.
          </p>
        </div>
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <input
            className="input"
            style={{ width: 150 }}
            placeholder="Reviewer name"
            value={reviewerName}
            onChange={(e) => setReviewerName(e.target.value)}
          />
          {(["PENDING", "RESOLVED", "ALL"] as const).map((f) => (
            <button key={f} className={`btn small ${filter === f ? "btn-primary" : ""}`} onClick={() => setFilter(f)}>
              {f}
            </button>
          ))}
        </div>
      </div>

      {message && <div className="alert-box alert-ok">{message}</div>}

      {items.length === 0 ? (
        <div className="empty-state">No {filter.toLowerCase()} review items.</div>
      ) : (
        <div style={{ display: "grid", gap: 14 }}>
          {items.map((it) => {
            const draft = drafts[it.review_id] || {
              value: it.independent_value ?? it.model_value ?? "",
              notes: "",
            };
            return (
              <div key={it.review_id} className="card">
                <div className="card-title">
                  <span>
                    <strong className="mono">{it.field_name}</strong>{" "}
                    <span className="muted small">({it.document_id}, p.{it.page_number})</span>
                  </span>
                  <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
                    <DecisionBadge decision={it.model_decision} />
                    <RiskBar value={it.overall_risk} />
                  </div>
                </div>

                <div className="grid-2" style={{ marginBottom: 10 }}>
                  <div className="small" style={{ display: "grid", gap: 5 }}>
                    <div>
                      <span className="muted">Model Value:</span>{" "}
                      <strong className="mono">{it.model_value ?? "null"}</strong>
                    </div>
                    <div>
                      <span className="muted">Independent Read:</span>{" "}
                      <span className="mono">{it.independent_value ?? "none"}</span>
                    </div>
                    <div>
                      <span className="muted">Crop Re-Read:</span>{" "}
                      <span className="mono">{it.crop_value ?? "none"}</span>
                    </div>
                    <strong>{it.verification?.verification_status ?? "Status unavailable"}</strong>
                    <div>OCR · {it.verification?.ocr_execution_status ?? "Unknown"} · {it.verification?.ocr_value ?? "No value"}</div>
                    {it.evidence?.map(e => <div key={e.evidence_id}>Page {e.page_number} · {e.source_text}</div>)}
                    <div>{it.verification?.contradiction_details?.join(" ")}</div>
                    <div className="muted">{it.decision_reasons.join(" ")}</div>
                  </div>

                  {it.status === "PENDING" ? (
                    <div style={{ display: "grid", gap: 8 }}>
                      <input
                        className="input mono"
                        placeholder="Corrected value (for Correct action)"
                        value={draft.value}
                        onChange={(e) =>
                          setDrafts((prev) => ({
                            ...prev,
                            [it.review_id]: { ...draft, value: e.target.value },
                          }))
                        }
                      />
                      <input
                        className="input"
                        placeholder="Reviewer notes"
                        value={draft.notes}
                        onChange={(e) =>
                          setDrafts((prev) => ({
                            ...prev,
                            [it.review_id]: { ...draft, notes: e.target.value },
                          }))
                        }
                      />
                      <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                        <button className="btn btn-accept" onClick={() => act(it, "accept")}>
                          <Check size={14} /> Accept
                        </button>
                        <button className="btn btn-primary" onClick={() => act(it, "correct")}>
                          <Edit3 size={14} /> Save Correction
                        </button>
                        <button className="btn btn-danger" onClick={() => act(it, "reject")}>
                          <X size={14} /> Reject
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="alert-box alert-ok" style={{ margin: 0 }}>
                      <div>
                        <strong>Resolved by {it.reviewer_name}:</strong>{" "}
                        <span className="mono">{it.reviewer_action?.toUpperCase()}</span>
                      </div>
                      <div className="small mono">
                        Reviewer value: {it.reviewer_value ?? "(rejected)"}
                      </div>
                      <div>{it.reviewed_at}</div>
                      {it.reviewer_notes && <div className="small muted">{it.reviewer_notes}</div>}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
