"""Create a small redacted Colab results bundle with manifest and checksums."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import zipfile
from datetime import datetime, timezone
from pathlib import Path

SECRET_RE = re.compile(r"(?i)\bhf_[A-Za-z0-9]{20,}\b|\bAKIA[0-9A-Z]{16}\b|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|(?:bearer\s+[A-Za-z0-9._~-]{20,}|(?:api[_-]?key|access[_-]?token|password)\s*[:=]\s*[^\s\",}]{12,})")


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=Path("colab/reports"))
    ap.add_argument("--output", type=Path, default=Path("colab/artifacts/colab_validation_results.zip"))
    args = ap.parse_args()
    source = args.source
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists() or args.output.with_suffix(args.output.suffix + ".sha256").exists():
        raise SystemExit("Output archive or checksum already exists; refusing to overwrite")
    stage = args.output.parent / "results-stage"
    if stage.exists() and any(stage.iterdir()):
        raise SystemExit("Refusing to reuse a non-empty results staging directory")
    stage.mkdir(exist_ok=True)
    files = ["preflight.json", "patram_inference.json", "e2e_validation.json", "checks.json"]
    for name in files:
        p = source / name
        if p.is_file():
            (stage / name).write_bytes(p.read_bytes())
    ocr_path = source / "ocr_validation.json"
    if ocr_path.is_file():
        ocr = json.loads(ocr_path.read_text(encoding="utf-8"))
        rows = ocr.get("results", [])
        safe = {"status": ocr.get("status"), "results": [{"case_id": f"case_{i+1}", "status": r.get("status"), "engine": r.get("engine"), "version": r.get("version"), "page_count": r.get("page_count"), "latency_ms": r.get("latency_ms"), "mean_word_confidence": r.get("mean_word_confidence"), "word_error_rate": r.get("word_error_rate"), "character_error_rate": r.get("character_error_rate"), "ground_truth_provided": r.get("ground_truth_provided"), "error_type": r.get("error_type")} for i, r in enumerate(rows)]}
        (stage / "ocr_summary.json").write_text(json.dumps(safe, indent=2), encoding="utf-8")
    bench_path = source / "ocr_benchmark.json"
    if bench_path.is_file():
        bench = json.loads(bench_path.read_text(encoding="utf-8"))
        (stage / "ocr_benchmark_summary.json").write_text(json.dumps({"summary": bench.get("summary", {}), "case_statuses": [{"category": c.get("category"), "status": c.get("status"), "cer": c.get("cer"), "wer": c.get("wer"), "latency_ms": c.get("latency_ms")} for c in bench.get("cases", [])]}, indent=2), encoding="utf-8")
    report = {"created_at_utc": datetime.now(timezone.utc).isoformat(), "classification": "LOCAL_MVP", "files": []}
    for p in sorted(stage.iterdir()):
        if p.is_file():
            if SECRET_RE.search(p.read_text(encoding="utf-8", errors="ignore")):
                raise SystemExit(f"Credential-like content found; result export aborted: {p.name}")
            report["files"].append({"path": p.name, "sha256": sha(p), "size_bytes": p.stat().st_size})
    (stage / "manifest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    with zipfile.ZipFile(args.output, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(stage.iterdir()):
            if p.is_file():
                zf.write(p, p.name)
    args.output.with_suffix(args.output.suffix + ".sha256").write_text(sha(args.output) + "  " + args.output.name + "\n", encoding="ascii")
    for p in stage.iterdir():
        p.unlink()
    stage.rmdir()
    print(json.dumps({"archive": str(args.output), "sha256": sha(args.output), "files": len(report["files"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
