import { useEffect, useState } from "react";
import { Play } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../services/api";
import type { EvaluationReport } from "../types/api";

export function BenchmarkPage({ onUpdated }: { onUpdated: () => void }) {
  const [latest, setLatest] = useState<EvaluationReport | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getEvaluations().then((r) => setLatest(r.latest));
  }, []);

  const runNow = async () => {
    setRunning(true);
    setError(null);
    try {
      const report = await api.runEvaluation();
      setLatest(report);
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Benchmark failed.");
    } finally {
      setRunning(false);
    }
  };

  const ablationChart = (latest?.experiments ?? []).map((e) => ({
    name: e.id,
    "Accepted Acc %": +(e.metrics.accepted_answer_accuracy * 100).toFixed(1),
    "Coverage %": +(e.metrics.coverage * 100).toFixed(1),
    "Silent Err %": +(e.metrics.silent_error_rate * 100).toFixed(1),
  }));

  const rcChart = (latest?.risk_coverage_curve ?? []).map((p) => ({
    coverage: +(p.coverage * 100).toFixed(1),
    silentError: +(p.silent_error_rate * 100).toFixed(1),
    condError: +(p.conditional_error_rate * 100).toFixed(1),
  }));

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Benchmark Dashboard (E1–E5)</h1>
          <p className="page-desc">
            Measured ablation results &amp; risk-coverage curve from PatramGuard-StressBench (strict dev/test split).
          </p>
        </div>
        <button className="btn btn-primary" disabled={running} onClick={runNow}>
          <Play size={14} /> {running ? "Running…" : "Run StressBench Evaluation"}
        </button>
      </div>

      {error && <div className="alert-box alert-error">{error}</div>}

      {latest?.is_mock_model && (
        <div className="alert-box alert-warn">
          <strong>Honest Mode Label:</strong> {latest.honesty_notice}
        </div>
      )}

      {!latest ? (
        <div className="empty-state">
          No benchmark run stored in database yet. Click <strong>Run StressBench Evaluation</strong> to measure E1–E5 live.
        </div>
      ) : (
        <>
          <div className="grid-4">
            <div className="card">
              <div className="kpi-label">E5 Accepted Accuracy</div>
              <div className="kpi-value" style={{ color: "var(--accept)" }}>
                {(latest.summary.e5_accepted_accuracy * 100).toFixed(1)}%
              </div>
              <div className="kpi-sub">{latest.total_samples} test samples</div>
            </div>
            <div className="card">
              <div className="kpi-label">E5 Coverage</div>
              <div className="kpi-value">{(latest.summary.e5_coverage * 100).toFixed(1)}%</div>
              <div className="kpi-sub">
                Review: {(latest.summary.e5_review_rate * 100).toFixed(1)}% · Abstain:{" "}
                {(latest.summary.e5_abstention_rate * 100).toFixed(1)}%
              </div>
            </div>
            <div className="card">
              <div className="kpi-label">Silent Error Rate (E5)</div>
              <div className="kpi-value" style={{ color: latest.summary.e5_silent_errors === 0 ? "var(--accept)" : "var(--abstain)" }}>
                {(latest.summary.e5_silent_error_rate * 100).toFixed(1)}%
              </div>
              <div className="kpi-sub">
                vs E1: {((latest.summary.e1_silent_error_rate ?? 0) * 100).toFixed(1)}%
              </div>
            </div>
            <div className="card">
              <div className="kpi-label">Security Test Pass</div>
              <div className="kpi-value" style={{ color: "var(--info)" }}>
                {latest.summary.e5_security_pass_rate !== null
                  ? `${(latest.summary.e5_security_pass_rate * 100).toFixed(0)}%`
                  : "N/A"}
              </div>
              <div className="kpi-sub">Prompt-injection cases</div>
            </div>
          </div>

          <div className="grid-2">
            <div className="card">
              <div className="card-title">E1–E5 Ablation: Accuracy, Coverage &amp; Silent Errors</div>
              <div style={{ width: "100%", height: 280 }}>
                <ResponsiveContainer>
                  <BarChart data={ablationChart}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e2d4a" />
                    <XAxis dataKey="name" stroke="#9fb0ca" />
                    <YAxis stroke="#9fb0ca" unit="%" />
                    <Tooltip contentStyle={{ background: "#0d1424", border: "1px solid #2b4068" }} />
                    <Legend />
                    <Bar dataKey="Accepted Acc %" fill="#10b981" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="Coverage %" fill="#38bdf8" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="Silent Err %" fill="#f43f5e" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card">
              <div className="card-title">Risk-Coverage Curve (E5 Threshold Sweep)</div>
              <div style={{ width: "100%", height: 280 }}>
                <ResponsiveContainer>
                  <LineChart data={rcChart}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e2d4a" />
                    <XAxis dataKey="coverage" stroke="#9fb0ca" unit="%" name="Coverage" />
                    <YAxis stroke="#9fb0ca" unit="%" />
                    <Tooltip contentStyle={{ background: "#0d1424", border: "1px solid #2b4068" }} />
                    <Legend />
                    <Line type="monotone" dataKey="silentError" name="Silent Err %" stroke="#14b8a6" strokeWidth={2.5} dot={{ r: 3 }} />
                    <Line type="monotone" dataKey="condError" name="Cond. Err %" stroke="#f59e0b" strokeWidth={2} strokeDasharray="4 4" dot={{ r: 2 }} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="card">
            <div className="card-title">Experiment Comparison Table ({latest.run_id})</div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Experiment</th>
                    <th>Exact Match</th>
                    <th>P / R / F1</th>
                    <th>Accepted Acc</th>
                    <th>Coverage</th>
                    <th>Review</th>
                    <th>Abstain</th>
                    <th>Quarant.</th>
                    <th>Silent Err</th>
                    <th>ECE</th>
                    <th>Security</th>
                  </tr>
                </thead>
                <tbody>
                  {latest.experiments.map((e) => (
                    <tr key={e.id}>
                      <td style={{ fontWeight: 500 }}>{e.label}</td>
                      <td className="mono">{((e.metrics.exact_match_accuracy ?? 0) * 100).toFixed(1)}%</td>
                      <td className="mono small">
                        {(e.metrics.precision ?? 0).toFixed(2)}/{(e.metrics.recall ?? 0).toFixed(2)}/{(e.metrics.f1_score ?? 0).toFixed(2)}
                      </td>
                      <td className="mono">{(e.metrics.accepted_answer_accuracy * 100).toFixed(1)}%</td>
                      <td className="mono">{(e.metrics.coverage * 100).toFixed(1)}%</td>
                      <td className="mono">{(e.metrics.review_rate * 100).toFixed(1)}%</td>
                      <td className="mono">{(e.metrics.abstention_rate * 100).toFixed(1)}%</td>
                      <td className="mono">{((e.metrics.quarantine_rate ?? 0) * 100).toFixed(1)}%</td>
                      <td className="mono" style={{ color: e.metrics.silent_error_rate > 0 ? "var(--abstain)" : "var(--accept)" }}>
                        {(e.metrics.silent_error_rate * 100).toFixed(1)}%
                      </td>
                      <td className="mono">{(e.metrics.ece ?? 0).toFixed(3)}</td>
                      <td className="mono">
                        {e.metrics.security_test_pass_rate !== null
                          ? `${(e.metrics.security_test_pass_rate * 100).toFixed(0)}%`
                          : "N/A"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
