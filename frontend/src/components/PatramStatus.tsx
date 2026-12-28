import { useState } from "react";
import { api } from "../services/api";
import type { SystemStatus } from "../types/api";

export function patramStatus(model: SystemStatus["model"]) {
  const check = model.verification;
  if (model.is_mock || check?.state === "blocked") return { label: "Inactive", tone: "off" };
  if (check?.state === "active" && check.checked_at && (check.valid_for_seconds ?? 0) > 0) {
    return { label: "Active", tone: "ok" };
  }
  if (check?.state === "failed") return { label: "Check failed", tone: "warn" };
  if (check?.state === "checking") return { label: "Checking", tone: "warn" };
  if (check?.state === "expired") return { label: "Recheck", tone: "warn" };
  return { label: "Unverified", tone: "warn" };
}

export function PatramStatus({ model, refresh }: { model: SystemStatus["model"]; refresh: () => Promise<void> }) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const check = model.verification;
  const { label, tone } = patramStatus(model);
  const remote = model.execution_mode === "real_patram_vllm";
  async function verify() {
    setPending(true);
    setError("");
    try {
      await api.verifyPatram();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not run verification.");
    } finally {
      await refresh();
      setPending(false);
    }
  }
  return <section className="patram-check" aria-live="polite">
    <div className={tone === "ok" && !pending ? "alert-box alert-ok" : "alert-box alert-warn"}>
      <strong>Patram 1.5 · {pending ? "Checking" : label}</strong>
      <div>{pending ? "Reading a synthetic invoice…" : check?.message || "No live verification from this server."}</div>
      {check?.checked_at && <small>Last check: {new Date(check.checked_at).toLocaleString()}</small>}
    </div>
    {check && label !== "Inactive" && <>
      <p>Run a synthetic image through {remote ? "the configured GPU endpoint" : "the local model"}. No uploaded documents are used. A passing check lasts five minutes.</p>
      <button type="button" className="btn btn-primary" disabled={pending || check.state === "checking"} onClick={verify}>
        {pending || check.state === "checking" ? "Checking Patram…" : "Verify Patram"}
      </button>
    </>}
    {error && <p role="alert">{error}</p>}
  </section>;
}
