import { AlertTriangle, CheckCircle2, EyeOff, ShieldAlert, ShieldCheck } from "lucide-react";

export function DecisionBadge({ decision }: { decision: string }) {
  if (decision === "ACCEPT") {
    return (
      <span className="badge badge-accept">
        <CheckCircle2 size={12} /> ACCEPT
      </span>
    );
  }
  if (decision === "SEND_FOR_REVIEW") {
    return (
      <span className="badge badge-review">
        <AlertTriangle size={12} /> REVIEW
      </span>
    );
  }
  if (decision === "QUARANTINED") {
    return (
      <span className="badge badge-abstain" style={{ borderColor: "rgba(244,63,94,0.8)", background: "rgba(244,63,94,0.24)" }}>
        <ShieldAlert size={12} /> QUARANTINED
      </span>
    );
  }
  return (
    <span className="badge badge-abstain">
      <EyeOff size={12} /> ABSTAIN
    </span>
  );
}

export function SecurityBadge({ status }: { status: string }) {
  if (status === "CLEAN") {
    return (
      <span className="badge badge-accept">
        <ShieldCheck size={12} /> CLEAN
      </span>
    );
  }
  if (status === "WARNING") {
    return (
      <span className="badge badge-review">
        <AlertTriangle size={12} /> WARNING
      </span>
    );
  }
  return (
    <span className="badge badge-abstain">
      <ShieldAlert size={12} /> {status}
    </span>
  );
}

export function RiskBar({ value }: { value: number }) {
  const pct = Math.round(Math.max(0, Math.min(1, value)) * 100);
  const color = pct <= 28 ? "#10b981" : pct <= 62 ? "#f59e0b" : "#f43f5e";
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
      <div className="risk-bar">
        <div className="risk-fill" style={{ width: `${pct}%`, background: color }} />
      </div>
      <span className="mono small" style={{ color }}>
        {value.toFixed(2)}
      </span>
    </div>
  );
}
