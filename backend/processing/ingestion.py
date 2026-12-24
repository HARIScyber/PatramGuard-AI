"""Document ingestion, magic-byte validation, hashing, and PDF structure inspection."""

from __future__ import annotations

import hashlib
from io import BytesIO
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
    error_code: str = "INVALID_DOCUMENT"
    detected_type: str = "unknown"
    issues: List[str] = field(default_factory=list)
    pdf_flags: List[str] = field(default_factory=list)
    sha256: str = ""
    size_bytes: int = 0


class UploadTooLargeError(ValueError):
    """Raised when a request exceeds the configured upload bound."""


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


async def read_upload_bounded(upload_file, max_bytes: int, chunk_size: int = 1024 * 1024) -> Tuple[bytes, str]:
    """Read an upload in bounded chunks and hash it as it arrives.

    The file is not persisted until this function completes, so an oversized or
    interrupted request cannot become a processable partial document.
    """
    digest = hashlib.sha256()
    chunks: List[bytes] = []
    total = 0
    while True:
        chunk = await upload_file.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise UploadTooLargeError(f"Upload exceeds the configured limit of {max_bytes} bytes.")
        digest.update(chunk)
        chunks.append(chunk)
    return b"".join(chunks), digest.hexdigest()


def validate_upload(
    filename: str,
    content: bytes,
    settings: Settings,
    content_type: str | None = None,
) -> ValidationResult:
    issues: List[str] = []
    pdf_flags: List[str] = []
    size_bytes = len(content)
    ext = Path(filename).suffix.lower()
    error_code = "INVALID_DOCUMENT"

    if size_bytes == 0:
        return ValidationResult(valid=False, issues=["Uploaded file is empty."], size_bytes=0)

    if size_bytes > settings.max_upload_bytes:
        error_code = "DOCUMENT_TOO_LARGE"
        issues.append(
            f"File size ({size_bytes / (1024*1024):.2f} MB) exceeds limit ({settings.max_upload_size_mb} MB)."
        )

    if ext not in settings.allowed_extension_list:
        error_code = "UNSUPPORTED_FORMAT"
        issues.append(f"Unsupported extension '{ext}'. Allowed: {', '.join(settings.allowed_extension_list)}.")

    expected_mimes = {
        ".pdf": {"application/pdf"},
        ".png": {"image/png"},
        ".jpg": {"image/jpeg"},
        ".jpeg": {"image/jpeg"},
    }
    if content_type and ext in expected_mimes and content_type.lower() not in expected_mimes[ext]:
        issues.append(f"MIME type '{content_type}' does not match extension '{ext}'.")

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

    # Inspect dimensions/page count without fully decoding raster pixels. These
    # checks prevent decompression bombs and unexpectedly expensive documents.
    if detected in (".png", ".jpg", ".jpeg"):
        try:
            from PIL import Image

            with Image.open(BytesIO(content)) as image:
                width, height = image.size
            if width > settings.max_image_width or height > settings.max_image_height:
                issues.append(
                    f"Image dimensions {width}x{height} exceed the configured limit "
                    f"of {settings.max_image_width}x{settings.max_image_height}."
                )
            if width * height > settings.max_decoded_pixels:
                issues.append("Image decoded pixel count exceeds the configured safety limit.")
        except Exception as exc:
            issues.append(f"Image structure could not be validated safely: {type(exc).__name__}.")
    elif detected == ".pdf":
        try:
            import pymupdf as fitz

            with fitz.open(stream=content, filetype="pdf") as pdf:
                if len(pdf) > settings.max_pdf_pages:
                    issues.append(
                        f"PDF page count ({len(pdf)}) exceeds the configured limit of {settings.max_pdf_pages}."
                    )
        except ModuleNotFoundError:
            # The processing stage will report an explicit dependency error;
            # do not reject otherwise security-scanned uploads at this gate.
            pass
        except Exception:
            # Keep active-content signatures authoritative so the security gate
            # can quarantine suspicious PDFs even when their structure is also
            # malformed. Clean malformed PDFs are rejected at upload time.
            if not pdf_flags:
                issues.append("PDF structure could not be validated safely.")

    return ValidationResult(
        valid=len(issues) == 0,
        error_code=error_code,
        detected_type=detected,
        issues=issues,
        pdf_flags=sorted(set(pdf_flags)),
        sha256=compute_sha256_bytes(content),
        size_bytes=size_bytes,
    )


def generate_document_id() -> str:
    return f"doc_{uuid.uuid4().hex[:16]}"
