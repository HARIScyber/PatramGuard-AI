"""Document ingestion, magic-byte validation, hashing, and PDF structure inspection."""

from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Tuple

from backend.config import Settings

MAGIC_SIGNATURES: Dict[str, List[bytes]] = {
    ".pdf": [b"%PDF-"],
    ".png": [b"\x89PNG\r\n\x1a\n"],
    ".jpg": [b"\xff\xd8\xff"],
    ".jpeg": [b"\xff\xd8\xff"],
}

SUSPICIOUS_PDF_TOKENS: List[Tuple[bytes, str]] = [
    (b"/JavaScript", "PDF_JAVASCRIPT"),
    (b"/JS ", "PDF_JS_SHORT"),
    (b"/JS(", "PDF_JS_INLINE"),
    (b"/JS<", "PDF_JS_HEX"),
    (b"/Launch", "PDF_LAUNCH_ACTION"),
    (b"/OpenAction", "PDF_OPEN_ACTION"),
    (b"/AA", "PDF_ADDITIONAL_ACTION"),
    (b"/EmbeddedFile", "PDF_EMBEDDED_FILE"),
    (b"/RichMedia", "PDF_RICH_MEDIA"),
    (b"/XFA", "PDF_XFA_FORM"),
    (b"/SubmitForm", "PDF_SUBMIT_FORM"),
    (b"/ImportData", "PDF_IMPORT_DATA"),
]


@dataclass
class ValidationResult:
    valid: bool
    detected_type: str = "unknown"
    issues: List[str] = field(default_factory=list)
    pdf_flags: List[str] = field(default_factory=list)
    sha256: str = ""
    size_bytes: int = 0


def sanitize_filename(filename: str) -> str:
    base = Path(filename).name
    cleaned = re.sub(r"[^A-Za-z0-9._\-]", "_", base).strip("._")
    return cleaned[:120] or "document"


def compute_sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compute_sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_upload(
    filename: str,
    content: bytes,
    settings: Settings,
) -> ValidationResult:
    issues: List[str] = []
    pdf_flags: List[str] = []
    size_bytes = len(content)
    ext = Path(filename).suffix.lower()

    if size_bytes == 0:
        return ValidationResult(valid=False, issues=["Uploaded file is empty."], size_bytes=0)

    if size_bytes > settings.max_upload_bytes:
        issues.append(
            f"File size ({size_bytes / (1024*1024):.2f} MB) exceeds limit ({settings.max_upload_size_mb} MB)."
        )

    if ext not in settings.allowed_extension_list:
        issues.append(f"Unsupported extension '{ext}'. Allowed: {', '.join(settings.allowed_extension_list)}.")

    # Magic-byte check
    detected = "unknown"
    for sig_ext, sigs in MAGIC_SIGNATURES.items():
        if any(content.startswith(s) for s in sigs):
            detected = sig_ext
            break

    if detected == "unknown":
        issues.append("File header magic bytes do not match a valid PDF, JPG, or PNG.")
    elif ext in (".jpg", ".jpeg") and detected in (".jpg", ".jpeg"):
        pass
    elif ext != detected and ext in MAGIC_SIGNATURES:
        issues.append(f"Extension mismatch: filename ends with '{ext}' but content header is '{detected}'.")

    # Double-extension / executable check
    lower_name = Path(filename).name.lower()
    for bad_ext in (".exe", ".bat", ".cmd", ".ps1", ".sh", ".js", ".vbs", ".dll"):
        if bad_ext in lower_name:
            issues.append(f"Suspicious executable token '{bad_ext}' in filename.")

    # PDF structure inspection without executing content
    if detected == ".pdf":
        for token, flag in SUSPICIOUS_PDF_TOKENS:
            if token in content:
                pdf_flags.append(flag)
        if b"%%EOF" not in content[-2048:]:
            pdf_flags.append("PDF_MISSING_EOF_MARKER")
        if b"/Encrypt" in content:
            pdf_flags.append("PDF_ENCRYPTED")

    return ValidationResult(
        valid=len(issues) == 0,
        detected_type=detected,
        issues=issues,
        pdf_flags=sorted(set(pdf_flags)),
        sha256=compute_sha256_bytes(content),
        size_bytes=size_bytes,
    )


def generate_document_id() -> str:
    return f"doc_{uuid.uuid4().hex[:16]}"
