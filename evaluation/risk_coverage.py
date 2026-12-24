"""Risk-coverage curve, confusion matrix, and reliability diagram plot generators."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List


def _configure_matplotlib_cache() -> Path:
    configured = os.environ.get("MPLCONFIGDIR")
    candidates = []
    if configured:
        candidates.append(Path(configured).expanduser())
    candidates.append(Path(__file__).resolve().parents[1] / "results" / ".matplotlib")
    for cache_dir in candidates:
        try:
            cache_dir.mkdir(parents=True, exist_ok=True)
            os.environ["MPLCONFIGDIR"] = str(cache_dir)
            return cache_dir
        except OSError:
            continue
    return Path(configured).expanduser() if configured else candidates[-1]


def _load_pyplot():
    _configure_matplotlib_cache()
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    return plt


def compute_risk_coverage_curve(
    samples: List[Dict[str, Any]],
    num_points: int = 21,
) -> List[Dict[str, float]]:
    if not samples:
        return []
    total = len(samples)
    curve: List[Dict[str, float]] = []
    for i in range(num_points):
        thresh = round(i / max(1, num_points - 1), 2)
        accepted = [
            s for s in samples if s.get("risk_score", 1.0) <= thresh and s.get("has_value", True)
        ]
        incorrect_acc = sum(1 for s in accepted if not s.get("is_correct", False))
        correct_acc = len(accepted) - incorrect_acc
        curve.append(
            {
                "threshold": thresh,
                "coverage": round(len(accepted) / total, 4),
                "silent_error_rate": round(incorrect_acc / total, 4),
                "conditional_error_rate": round(incorrect_acc / len(accepted), 4) if accepted else 0.0,
                "accepted_accuracy": round(correct_acc / len(accepted), 4) if accepted else 0.0,
                "accepted_count": len(accepted),
            }
        )
    return curve


def save_risk_coverage_plot(curve: List[Dict[str, float]], out_path: Path) -> bool:
    if not curve:
        return False
    try:
        plt = _load_pyplot()

        cov = [p["coverage"] * 100 for p in curve]
        ser = [p["silent_error_rate"] * 100 for p in curve]
        cer = [p["conditional_error_rate"] * 100 for p in curve]

        fig, ax = plt.subplots(figsize=(7.5, 4.5), dpi=140)
        fig.patch.set_facecolor("#0f172a")
        ax.set_facecolor("#1e293b")
        ax.plot(cov, ser, marker="o", linewidth=2.2, markersize=4, color="#2dd4bf", label="Silent Error Rate (%)")
        ax.plot(cov, cer, marker="s", linewidth=2.0, markersize=3.5, color="#fbbf24", linestyle="--", label="Conditional Risk (%)")
        ax.set_xlabel("Coverage (% fields accepted)", color="#e2e8f0")
        ax.set_ylabel("Error Rate (%)", color="#e2e8f0")
        ax.set_title("PatramGuard AI — Risk-Coverage Curve (E5)", color="#f8fafc", pad=12)
        ax.tick_params(colors="#cbd5e1")
        ax.grid(True, linestyle=":", color="#475569", alpha=0.6)
        ax.legend(facecolor="#0f172a", edgecolor="#475569", labelcolor="#f8fafc")
        for spine in ax.spines.values():
            spine.set_color("#475569")

        out_path.parent.mkdir(parents=True, exist_ok=True)
        fig.tight_layout()
        fig.savefig(str(out_path))
        plt.close(fig)
        return True
    except Exception:
        return False


def save_confusion_matrix_plot(e5_records: List[Dict[str, Any]], out_path: Path) -> bool:
    """Plot 2x4 confusion matrix: Ground-Truth Validity vs PatramGuard Decision."""
    if not e5_records:
        return False
    try:
        plt = _load_pyplot()
        import numpy as np

        decisions = ["ACCEPT", "SEND_FOR_REVIEW", "ABSTAIN", "QUARANTINED"]
        mat = np.zeros((2, len(decisions)), dtype=int)
        for r in e5_records:
            row = 0 if r.get("is_correct", False) else 1
            dec = r.get("decision", "ABSTAIN")
            col = decisions.index(dec) if dec in decisions else 2
            mat[row, col] += 1

        fig, ax = plt.subplots(figsize=(7.6, 3.8), dpi=140)
        fig.patch.set_facecolor("#0f172a")
        ax.set_facecolor("#1e293b")
        im = ax.imshow(mat, cmap="YlGnBu", aspect="auto")
        ax.set_xticks(range(len(decisions)))
        ax.set_xticklabels(["ACCEPT", "REVIEW", "ABSTAIN", "QUARANTINED"], color="#e2e8f0")
        ax.set_yticks([0, 1])
        ax.set_yticklabels(["Correct Field", "Incorrect / Threat"], color="#e2e8f0")
        ax.set_title("PatramGuard AI — Decision Confusion Matrix (E5)", color="#f8fafc", pad=12)
        for r_i in range(2):
            for c_i in range(len(decisions)):
                val = mat[r_i, c_i]
                ax.text(c_i, r_i, str(val), ha="center", va="center", color="#0f172a" if val > mat.max() * 0.5 else "#f8fafc", fontsize=13, fontweight="bold")
        fig.colorbar(im, ax=ax, fraction=0.04, pad=0.03)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        fig.tight_layout()
        fig.savefig(str(out_path))
        plt.close(fig)
        return True
    except Exception:
        return False


def save_reliability_diagram(bins: List[Dict[str, Any]], ece: float, out_path: Path) -> bool:
    """Plot reliability diagram: avg confidence (1 - risk) vs empirical accuracy."""
    if not bins:
        return False
    try:
        plt = _load_pyplot()

        confs = [b["avg_confidence"] for b in bins]
        accs = [b["avg_accuracy"] for b in bins]

        fig, ax = plt.subplots(figsize=(5.6, 4.6), dpi=140)
        fig.patch.set_facecolor("#0f172a")
        ax.set_facecolor("#1e293b")
        ax.plot([0, 1], [0, 1], "--", color="#64748b", label="Perfect Calibration")
        ax.bar(confs, accs, width=0.08, alpha=0.82, color="#14b8a6", edgecolor="#0d9488", label="Observed Accuracy")
        ax.set_xlabel("Confidence (1 − Risk Score)", color="#e2e8f0")
        ax.set_ylabel("Empirical Accuracy", color="#e2e8f0")
        ax.set_title(f"Reliability Diagram (ECE = {ece:.3f})", color="#f8fafc", pad=12)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1.05)
        ax.tick_params(colors="#cbd5e1")
        ax.legend(facecolor="#0f172a", edgecolor="#475569", labelcolor="#f8fafc")
        ax.grid(True, linestyle=":", color="#475569", alpha=0.5)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        fig.tight_layout()
        fig.savefig(str(out_path))
        plt.close(fig)
        return True
    except Exception:
        return False
