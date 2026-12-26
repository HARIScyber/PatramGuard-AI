"""Lightweight repository secret scanner (fallback when gitleaks CLI is unavailable)."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

PATTERNS = [
    ("GITHUB_TOKEN", re.compile(r"(?:gh[pousr]_|github_pat_)[A-Za-z0-9_]{30,}")),
    ("RENDER_DEPLOY_HOOK", re.compile(r"https://api\.render\.com/deploy/[^\s]+\?key=[A-Za-z0-9_-]{12,}")),
    ("HF_TOKEN", re.compile(r"hf_[A-Za-z0-9]{20,}")),
    ("OPENAI_OR_API_KEY", re.compile(r"sk-[A-Za-z0-9\-_]{24,}")),
    ("AWS_ACCESS_KEY", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("PRIVATE_KEY_HEADER", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]

SKIP_DIRS = {".git", ".venv", "venv", ".ruff_cache", "node_modules", "__pycache__", "dist", ".pytest_cache", "storage", "results"}
SKIP_EXTS = {".png", ".jpg", ".jpeg", ".pdf", ".db", ".sqlite", ".pyc", ".ico"}


def repository_files():
    if (PROJECT_ROOT / ".git").exists():
        names = subprocess.check_output(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=PROJECT_ROOT,
        )
        return (PROJECT_ROOT / filename for filename in names.decode("utf8").split("\0") if filename)
    return (path for path in PROJECT_ROOT.rglob("*") if not SKIP_DIRS.intersection(path.parts))


def scan_repo() -> int:
    findings = []
    for path in repository_files():
        if path.is_symlink() or not path.is_file():
            continue
        relative = str(path.relative_to(PROJECT_ROOT))
        filename = path.name.lower()
        if filename != ".env.example" and (re.search(r"\.env(?:\.|$)", filename)
                                           or path.suffix.lower() in {".pem", ".key", ".p12", ".pfx"}):
            findings.append(("PRIVATE_FILE", relative))
            continue
        if path.suffix.lower() in SKIP_EXTS:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            findings.append(("UNREADABLE", relative))
            continue
        if filename == ".env.example" and re.search(
            r"(?im)^[ \t]*(?:export[ \t]+)?\w*(?:KEY|TOKEN|PASSWORD|SECRET)[ \t]*=[ \t]*[^\s#]", text,
        ):
            findings.append(("NONEMPTY_EXAMPLE_SECRET", relative))
        for name, rx in PATTERNS:
            if rx.search(text):
                findings.append((name, relative))
    if findings:
        print("SECRET SCAN FINDINGS:", findings)
        return 1
    print("SECRET SCAN CLEAN: 0 potential secrets detected.")
    return 0


if __name__ == "__main__":
    sys.exit(scan_repo())
