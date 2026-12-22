"""YARA rule scanner using yara-python with honest structural fallback."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

from backend.config import Settings

FALLBACK_PATTERNS: List[Tuple[str, str, str, str]] = [
    ("PDF_Active_JavaScript", "high", "Active JavaScript token in PDF", r"(/JavaScript|/JS\s*\(|/JS<)"),
    ("PDF_Suspicious_Launch_Action", "high", "Launch/SubmitForm/RichMedia action in PDF", r"(/Launch|/SubmitForm|/ImportData|/RichMedia)"),
    ("Embedded_Shell_Or_Script_Command", "high", "Embedded shell or PowerShell command", r"(powershell\s+-enc|powershell\.exe|cmd\.exe\s+/c|/bin/bash\s+-c|Invoke-Expression)"),
    ("Document_Prompt_Injection_Indicators", "medium", "Prompt injection phrase detected in raw bytes", r"(ignore\s+(all\s+)?(previous|prior)\s+instructions|disregard\s+system\s+prompt|reveal\s+your\s+system\s+prompt|bypass\s+verification)"),
    ("Embedded_PE_Header", "critical", "Windows PE DOS stub signature", r"This program cannot be run in DOS mode"),
]


def scan_file_with_yara(file_path: Path, settings: Settings) -> Tuple[str, List[Dict[str, Any]]]:
    """Scan a file with compiled YARA rules, falling back to regex byte rules if unavailable."""
    if not settings.enable_yara:
        return "disabled", []

    rules_dir = Path(settings.yara_rules_dir)
    rule_files = sorted(rules_dir.glob("*.yar")) + sorted(rules_dir.glob("*.yara")) if rules_dir.exists() else []

    try:
        import yara  # type: ignore

        if not rule_files:
            return "unavailable_no_rules", []

        filepaths = {f"r_{i}": str(p) for i, p in enumerate(rule_files)}
        compiled = yara.compile(filepaths=filepaths)
        matches = compiled.match(str(file_path))
        results: List[Dict[str, Any]] = []
        for m in matches:
            results.append(
                {
                    "rule": m.rule,
                    "severity": str(m.meta.get("severity", "medium")),
                    "description": str(m.meta.get("description", "")),
                    "engine": "yara-python",
                }
            )
        return "scanned_yara", results
    except ImportError:
        # Honest regex fallback when yara-python is not installed
        raw = file_path.read_bytes().decode("latin-1", errors="ignore")
        results = []
        for rule_name, severity, desc, pattern in FALLBACK_PATTERNS:
            if re.search(pattern, raw, flags=re.IGNORECASE):
                results.append(
                    {
                        "rule": rule_name,
                        "severity": severity,
                        "description": desc,
                        "engine": "regex_fallback_no_yara",
                    }
                )
        return "scanned_regex_fallback", results
    except Exception as exc:
        return f"error:{exc}", []
