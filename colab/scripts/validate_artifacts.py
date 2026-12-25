"""Validate a redacted Colab result ZIP and safely import without overwriting."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import stat
import zipfile
from pathlib import Path, PurePosixPath

SECRET_PATTERNS = [re.compile(r"(?i)\bhf_[A-Za-z0-9]{20,}\b"), re.compile(r"\bAKIA[0-9A-Z]{16}\b"), re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"), re.compile(r"(?i)bearer\s+[A-Za-z0-9._~-]{20,}"), re.compile(r"(?i)(?:api[_-]?key|access[_-]?token|password)\s*[:=]\s*[^\s\",}]{12,}") ]
ALLOWED_SUFFIXES = {".json", ".md", ".txt", ".csv"}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("archive", type=Path)
    ap.add_argument("--sha256", required=True, help="Expected archive SHA-256 from the Colab output.")
    ap.add_argument("--destination", type=Path, default=Path("reports/colab_gpu"))
    args = ap.parse_args()
    if args.archive.stat().st_size > 100 * 1024 * 1024:
        raise SystemExit("Archive exceeds the 100 MiB import limit")
    raw = args.archive.read_bytes()
    digest = sha(raw)
    if args.sha256 and digest.lower() != args.sha256.lower():
        raise SystemExit("Archive checksum mismatch")
    with zipfile.ZipFile(args.archive) as zf:
        infos = zf.infolist()
        if sum(i.file_size for i in infos) > 100 * 1024 * 1024:
            raise SystemExit("Expanded archive exceeds the 100 MiB import limit")
        names = [i.filename for i in infos]
        if len(names) != len(set(names)):
            raise SystemExit("Duplicate archive paths")
        for info in infos:
            p = PurePosixPath(info.filename)
            if p.is_absolute() or ".." in p.parts or "\\" in info.filename or ":" in info.filename or len(p.parts) != 1 or p.name in {"", "."}:
                raise SystemExit(f"Unsafe path: {info.filename}")
            if p.name != "manifest.json" and p.suffix.lower() not in ALLOWED_SUFFIXES:
                raise SystemExit(f"Unexpected file type: {info.filename}")
            mode = info.external_attr >> 16
            if stat.S_ISLNK(mode):
                raise SystemExit(f"Symlink rejected: {info.filename}")
            if info.file_size > 20 * 1024 * 1024:
                raise SystemExit(f"Oversized result file: {info.filename}")
        if "manifest.json" not in names:
            raise SystemExit("Missing manifest.json")
        manifest_data = zf.read("manifest.json")
        manifest_text = manifest_data.decode("utf-8", errors="ignore")
        if any(p.search(manifest_text) for p in SECRET_PATTERNS):
            raise SystemExit("Credential-like content rejected in manifest")
        manifest = json.loads(manifest_data)
        manifest_paths = [entry["path"] for entry in manifest.get("files", [])]
        if len(manifest_paths) != len(set(manifest_paths)):
            raise SystemExit("Duplicate manifest file path")
        expected = {entry["path"]: entry["sha256"] for entry in manifest.get("files", [])}
        if set(expected) != set(names) - {"manifest.json"}:
            raise SystemExit("Manifest file set does not match archive")
        payloads: dict[str, bytes] = {}
        for name, wanted in expected.items():
            data = zf.read(name)
            if sha(data) != wanted:
                raise SystemExit(f"File checksum mismatch: {name}")
            decoded = data.decode("utf-8", errors="ignore")
            if any(p.search(decoded) for p in SECRET_PATTERNS):
                raise SystemExit(f"Credential-like content rejected: {name}")
            payloads[name] = data
    destination = args.destination.resolve()
    if destination.exists() and any(destination.iterdir()):
        raise SystemExit("Destination is non-empty; refusing to overwrite existing reports")
    destination.mkdir(parents=True, exist_ok=True)
    for name, data in payloads.items():
        target = destination / name
        if target.exists():
            raise SystemExit(f"Target exists; preserving it: {target}")
        target.write_bytes(data)
    summary = {"archive": args.archive.name, "archive_sha256": digest, "imported": sorted(payloads), "classification": manifest.get("classification", "unknown")}
    (destination / "IMPORT_MANIFEST.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
