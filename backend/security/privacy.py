"""PII detection (Presidio when available + regex fallback), masking, and deletion helpers."""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Dict, List, Tuple

logger = logging.getLogger(__name__)

PII_PATTERNS: List[Tuple[str, str]] = [
    ("AADHAAR", r"\b\d{4}\s?\d{4}\s?\d{4}\b"),
    ("PAN", r"\b[A-Z]{5}\d{4}[A-Z]\b"),
    ("GSTIN", r"\b\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]\b"),
    ("EMAIL", r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"),
    ("PHONE", r"(?:\+91[\-\s]?)?\b[6-9]\d{9}\b|\b\+\d{1,3}[\-\s]?\d{7,12}\b"),
    ("SSN", r"\b\d{3}\-\d{2}\-\d{4}\b"),
    ("IFSC", r"\b[A-Z]{4}0[A-Z0-9]{6}\b"),
]

_PRESIDIO_ANALYZER = None
_PRESIDIO_TRIED = False


def _get_presidio():
    global _PRESIDIO_ANALYZER, _PRESIDIO_TRIED
    if _PRESIDIO_TRIED:
        return _PRESIDIO_ANALYZER
    _PRESIDIO_TRIED = True
    try:
        from presidio_analyzer import AnalyzerEngine  # type: ignore

        _PRESIDIO_ANALYZER = AnalyzerEngine()
    except Exception:
        _PRESIDIO_ANALYZER = None
    return _PRESIDIO_ANALYZER


def detect_pii(text: str) -> Dict:
    """Detect PII entity types using Microsoft Presidio if installed, else regex engine."""
    if not text or not text.strip():
        return {"detected": False, "types": [], "engine": "regex"}

    found_types = set()
    engine = "regex"

    analyzer = _get_presidio()
    if analyzer is not None:
        try:
            results = analyzer.analyze(text=text, language="en")
            for r in results:
                found_types.add(r.entity_type)
            engine = "presidio"
        except Exception as exc:
            logger.debug("Presidio error, using regex fallback: %s", exc)

    for label, pattern in PII_PATTERNS:
        if re.search(pattern, text):
            found_types.add(label)

    return {
        "detected": len(found_types) > 0,
        "types": sorted(found_types),
        "engine": engine,
    }


def mask_sensitive_value(value: str | None) -> str | None:
    """Mask middle characters of sensitive field values for safe UI/logs."""
    if value is None:
        return None
    s = value.strip()
    if len(s) <= 4:
        return "*" * len(s)
    if "@" in s:
        local, domain = s.split("@", 1)
        return f"{local[:1]}***@{domain}"
    return f"{s[:2]}{'*' * max(3, len(s) - 4)}{s[-2:]}"


def mask_pii_in_text(text: str) -> str:
    """Redact matched PII values before emitting log lines."""
    if not text:
        return text
    out = text
    for label, pattern in PII_PATTERNS:
        out = re.sub(pattern, f"[REDACTED_{label}]", out)
    return out


def safe_delete_paths(paths: List[Path], storage_root: Path) -> int:
    """Safely remove stored files strictly inside storage_root."""
    root = storage_root.resolve()
    removed = 0
    for p in paths:
        try:
            rp = p.resolve()
            if root in rp.parents and rp.is_file():
                rp.unlink()
                removed += 1
        except Exception:
            continue
    return removed
