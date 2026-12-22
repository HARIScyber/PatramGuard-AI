"""PII- and secret-sanitizing logging filter for PatramGuard AI."""

from __future__ import annotations

import logging

from backend.security.privacy import mask_pii_in_text
from backend.security.prompt_protection import redact_secrets


class SanitizingLogFilter(logging.Filter):
    """Redacts API keys, HF tokens, and PII patterns from emitted log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        sanitized = mask_pii_in_text(redact_secrets(msg))
        record.msg = sanitized
        record.args = ()
        return True


def configure_safe_logging(level: int = logging.INFO) -> None:
    root = logging.getLogger()
    if not any(isinstance(f, SanitizingLogFilter) for f in root.filters):
        root.addFilter(SanitizingLogFilter())
    if not root.handlers:
        logging.basicConfig(
            level=level,
            format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        )
