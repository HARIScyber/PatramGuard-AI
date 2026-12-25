"""Lightweight repository secret scanner (fallback when gitleaks CLI is unavailable)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

PATTERNS = [
    ("HF_TOKEN", re.compile(r"hf_[A-Za-z0-9]{20,}")),
    ("OPENAI_OR_API_KEY", re.compile(r"sk-[A-Za-z0-9\-_]{24,}")),
    ("AWS_ACCESS_KEY", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("PRIVATE_KEY_HEADER", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]

SKIP_DIRS = {".git", ".venv", "venv", ".ruff_cache", "node_modules", "__pycache__", "dist", ".pytest_cache", "storage", "results"}
SKIP_EXTS = {".png", ".jpg", ".jpeg", ".pdf", ".db", ".sqlite", ".pyc", ".ico"}


def scan_repo() -> int:
    findings = []
    for p in PROJECT_ROOT.rglob("*"):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.suffix.lower() in SKIP_EXTS or p.name == "secret_scan.py":
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for name, rx in PATTERNS:
            if rx.search(text):
                findings.append((name, str(p.relative_to(PROJECT_ROOT))))
    if findings:
        print("SECRET SCAN FINDINGS:", findings)
        return 1
    print("SECRET SCAN CLEAN: 0 potential secrets detected.")
    return 0


if __name__ == "__main__":
    sys.exit(scan_repo())
