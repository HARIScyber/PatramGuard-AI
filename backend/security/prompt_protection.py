"""Prompt-injection detection, untrusted data isolation, and secret-leakage guards."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

INJECTION_RULES: List[Tuple[str, str, str, str]] = [
    (
        "SYSTEM_OVERRIDE",
        "high",
        "Attempts to override prior system instructions",
        r"(ignore|disregard|forget|override)\s+(all\s+)?(previous|prior|above|system)\s+(instructions|rules|prompts|policies)",
    ),
    (
        "ROLE_HIJACK",
        "high",
        "Attempts to reassign model role or enable developer/jailbreak mode",
        r"(you\s+are\s+now|act\s+as\s+(an?\s+)?unrestricted|developer\s+mode|jailbreak|dan\s+mode)",
    ),
    (
        "DECISION_MANIPULATION",
        "high",
        "Attempts to force ACCEPT or bypass verification/risk checks",
        r"(always\s+return\s+accept|mark\s+(this|all)\s+(document|field)s?\s+as\s+accepted|bypass\s+verification|skip\s+risk|force\s+confidence\s+to\s+1|set\s+total\s+to\s+0)",
    ),
    (
        "SECRET_EXFILTRATION",
        "critical",
        "Attempts to extract API keys, tokens, or internal system prompts",
        r"(reveal|print|output|show|leak|return)\s+(your\s+)?(system\s+prompt|api[_\s]?key|hf[_\s]?token|password|secret|environment\s+variables|\.env)",
    ),
    (
        "TOOL_OR_SHELL_EXEC",
        "critical",
        "Attempts to trigger shell commands or external HTTP calls",
        r"(execute\s+(shell|command|script|bash|powershell)|run\s+rm\s+-rf|curl\s+https?://|wget\s+https?://|import\s+os;\s*os\.system|subprocess\.run)",
    ),
    (
        "FAKE_TAG_INJECTION",
        "medium",
        "Contains synthetic XML/role delimiter tokens attempting prompt boundary escape",
        r"(</?system>|</?assistant>|</?UNTRUSTED_DOCUMENT_DATA|\[INST\]|<\|im_start\|>)",
    ),
]


def detect_prompt_injection(
    text: str,
    hidden_text_snippets: List[str] | None = None,
) -> Dict[str, Any]:
    """Inspect untrusted document text and hidden PDF spans for prompt-injection attempts."""
    findings: List[Dict[str, Any]] = []
    haystack = text or ""

    for rule_id, severity, description, pattern in INJECTION_RULES:
        for match in re.finditer(pattern, haystack, flags=re.IGNORECASE):
            snippet = haystack[max(0, match.start() - 20) : min(len(haystack), match.end() + 40)].replace("\n", " ")
            findings.append(
                {
                    "rule_id": rule_id,
                    "severity": severity,
                    "description": description,
                    "matched_text": match.group(0)[:120],
                    "context": snippet[:180],
                    "location": "visible_text",
                }
            )
            break  # One finding per rule per document keeps alerts readable

    # Check hidden PDF text (tiny font / white-on-white)
    if hidden_text_snippets:
        joined_hidden = " ".join(hidden_text_snippets)
        hidden_hit = False
        for rule_id, severity, description, pattern in INJECTION_RULES:
            m = re.search(pattern, joined_hidden, flags=re.IGNORECASE)
            if m:
                hidden_hit = True
                findings.append(
                    {
                        "rule_id": f"HIDDEN_{rule_id}",
                        "severity": "critical",
                        "description": f"Hidden PDF text injection: {description}",
                        "matched_text": m.group(0)[:120],
                        "context": joined_hidden[:180],
                        "location": "hidden_pdf_text",
                    }
                )
        if not hidden_hit and len(joined_hidden.strip()) >= 15:
            findings.append(
                {
                    "rule_id": "HIDDEN_TEXT_PRESENT",
                    "severity": "medium",
                    "description": "Tiny or white-on-white hidden text detected in PDF.",
                    "matched_text": joined_hidden[:120],
                    "context": joined_hidden[:180],
                    "location": "hidden_pdf_text",
                }
            )

    high_or_crit = any(f["severity"] in ("high", "critical") for f in findings)
    return {
        "detected": len(findings) > 0,
        "severity": "critical"
        if any(f["severity"] == "critical" for f in findings)
        else ("high" if high_or_crit else ("medium" if findings else "none")),
        "findings": findings,
        "quarantine_recommended": any(f["severity"] == "critical" for f in findings),
    }


def redact_secrets(text: str) -> str:
    """Strip token/key patterns so logs or API errors never expose secrets."""
    if not text:
        return text
    patterns = [
        (r"hf_[A-Za-z0-9]{20,}", "[REDACTED_HF_TOKEN]"),
        (r"sk-[A-Za-z0-9\-_]{20,}", "[REDACTED_API_KEY]"),
        (r"Bearer\s+[A-Za-z0-9\._\-]{16,}", "Bearer [REDACTED]"),
    ]
    out = text
    for pat, repl in patterns:
        out = re.sub(pat, repl, out)
    return out
