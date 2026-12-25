"""Create and scan a sanitized source ZIP from an explicit allowlist."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "colab" / "artifacts" / "patramguard_colab_source.zip"
DENY_PARTS = {".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache", "uploads", "downloads", "quarantine", "pages", "crops", "preprocessed"}
DENY_NAMES = {".env", ".env.local", "credentials.json", "service-account.json"}
SECRET_RE = re.compile(rb"\bhf_[A-Za-z0-9]{20,}\b|\bAKIA[0-9A-Z]{16}\b|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    allow_roots = ["backend", "evaluation", "tests", "security_rules", "datasets/demo", "datasets/ocr_benchmark", "colab", "reports"]
    allow_files = [".env.example", "requirements.txt", "README.md", "scripts/verify_real_patram.py", "scripts/benchmark_ocr.py", "scripts/secret_scan.py", "scripts/run_patram_gpu_validation.py"]
    chosen: set[Path] = set()
    for rel in allow_files:
        p = ROOT / rel
        if p.is_file():
            chosen.add(p)
    for rel in allow_roots:
        base = ROOT / rel
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if not p.is_file():
                continue
            rp = p.relative_to(ROOT)
            if any(part in DENY_PARTS for part in rp.parts) or p.name in DENY_NAMES:
                continue
            if rel == "colab" and ("artifacts" in rp.parts or rp.name == "patramguard_colab_gpu.ipynb"):
                # Notebook is intentionally included below; artifacts are not recursively included.
                if "artifacts" in rp.parts:
                    continue
            chosen.add(p)
    entries = []
    contents: dict[str, bytes] = {}
    for path in sorted(chosen):
        if path.is_symlink():
            raise SystemExit(f"Symlink rejected from source bundle: {path.relative_to(ROOT)}")
        rel = path.relative_to(ROOT).as_posix()
        data = path.read_bytes()
        if SECRET_RE.search(data):
            raise SystemExit(f"Secret-like content found; bundle aborted: {rel}")
        if path.suffix.lower() in {".pdf", ".png", ".jpg", ".jpeg"} and not rel.startswith("datasets/demo/"):
            raise SystemExit(f"Unexpected private/media document rejected: {rel}")
        contents[rel] = data
        entries.append({"path": rel, "size_bytes": len(data), "sha256": digest(data)})
    try:
        source_commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        source_commit = "unknown"
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.strip() != ""
    manifest = {"created_at_utc": datetime.now(timezone.utc).isoformat(), "source_branch": "phase5/ocr-verification-and-ci", "source_commit": source_commit, "source_tree_dirty": dirty, "allowlist_roots": allow_roots, "allowlist_files": allow_files, "denylist_parts": sorted(DENY_PARTS), "denylist_names": sorted(DENY_NAMES), "files": entries}
    contents["SOURCE_MANIFEST.json"] = json.dumps(manifest, indent=2).encode("utf-8") + b"\n"
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUTPUT, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in contents.items():
            info = zipfile.ZipInfo(name)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            zf.writestr(info, data)
    # Scan the completed archive again, including file names and payloads.
    with zipfile.ZipFile(OUTPUT) as zf:
        names = zf.namelist()
        if len(names) != len(set(names)) or any(Path(n).is_absolute() or ".." in Path(n).parts or "\\" in n or ":" in n for n in names):
            OUTPUT.unlink(missing_ok=True)
            raise SystemExit("Archive path-integrity scan failed")
        if set(names) != {entry["path"] for entry in entries} | {"SOURCE_MANIFEST.json"}:
            OUTPUT.unlink(missing_ok=True)
            raise SystemExit("Archive manifest membership check failed")
        for entry in entries:
            if digest(zf.read(entry["path"])) != entry["sha256"]:
                OUTPUT.unlink(missing_ok=True)
                raise SystemExit(f"Archive content checksum failed: {entry['path']}")
        for name in names:
            if any(part in DENY_PARTS for part in Path(name).parts) or Path(name).name in DENY_NAMES:
                OUTPUT.unlink(missing_ok=True)
                raise SystemExit(f"Excluded path found in source archive: {name}")
            if SECRET_RE.search(zf.read(name)):
                OUTPUT.unlink(missing_ok=True)
                raise SystemExit(f"Archive secret scan failed: {name}")
    sha = digest(OUTPUT.read_bytes())
    OUTPUT.with_suffix(".zip.sha256").write_text(sha + "  " + OUTPUT.name + "\n", encoding="ascii")
    print(json.dumps({"archive": str(OUTPUT), "sha256": sha, "files": len(entries), "bytes": OUTPUT.stat().st_size, "manifest": str(OUTPUT.parent / "SOURCE_MANIFEST.json")}))
    (OUTPUT.parent / "SOURCE_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
